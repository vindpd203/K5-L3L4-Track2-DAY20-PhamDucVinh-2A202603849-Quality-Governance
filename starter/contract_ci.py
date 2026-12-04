from typing import Literal

from lib.contracts import (contract_columns, contract_primary_key, enum, fixture_valid, logical_type,
                           migration_matches, valid_contract, version)
from lib.types import Approval, Change, CiResult, Contract, Migration, Ownership


def classify_changes(base: Contract, proposed: Contract) -> list[Change]:
    """Nhận hợp đồng ODCS base và candidate đã đọc.
    Trả danh sách Change có trường, dạng thay đổi và mức tương thích.
    Đổi tên được biểu diễn bằng hai thay đổi. Xét cả enum, khóa chính và mô tả.
    Đổi status thành order_status từ 1.4.0 lên 1.5.0 tạo 2 thay đổi phá tương thích.
    kind thuộc REMOVE, ADD, TYPE, REQUIRED, ENUM, DESCRIPTION, CLASSIFICATION, PRIMARY_KEY.
    classification là BREAKING hoặc COMPATIBLE theo docs/CONTRACT_RULES.md.
    Phần cột mất và cột thêm đã cấp sẵn. Cần bổ sung cột chung và khóa chính.

    Khi bị kẹt, xem docs/PSEUDOCODE.md và Ch4 s32–s44, Ch6 s59–s66 và s95.
    """
    old, new = contract_columns(base), contract_columns(proposed)
    changes = []
    for field in sorted(old.keys() - new.keys()):
        changes.append(Change(field, "REMOVE", "BREAKING", old[field]))
    for field in sorted(new.keys() - old.keys()):
        classification = "BREAKING" if new[field].get("required") else "COMPATIBLE"
        changes.append(Change(field, "ADD", classification, after=new[field]))
    for field in sorted(old.keys() & new.keys()):
        before, after = old[field], new[field]
        t0, t1 = logical_type(before), logical_type(after)
        if t0 != t1:
            # int -> bigint widens; every other type change breaks readers.
            classification = "COMPATIBLE" if (t0, t1) == ("int", "bigint") else "BREAKING"
            changes.append(Change(field, "TYPE", classification, t0, t1))
        if bool(before.get("required")) != bool(after.get("required")):
            classification = "BREAKING" if after.get("required") else "COMPATIBLE"
            changes.append(Change(field, "REQUIRED", classification,
                                  bool(before.get("required")), bool(after.get("required"))))
        e0, e1 = enum(before), enum(after)
        if e0 is not None or e1 is not None:
            if e0 is None:
                classification = "BREAKING"  # unrestricted -> restricted domain
            elif e1 is None:
                classification = "COMPATIBLE"
            elif set(e0) == set(e1):
                classification = None
            else:
                classification = "COMPATIBLE" if set(e0) <= set(e1) else "BREAKING"
            if classification:
                changes.append(Change(field, "ENUM", classification, e0, e1))
        if before.get("description") != after.get("description"):
            changes.append(Change(field, "DESCRIPTION", "COMPATIBLE",
                                  before.get("description"), after.get("description")))
        if before.get("classification") != after.get("classification"):
            changes.append(Change(field, "CLASSIFICATION", "COMPATIBLE",
                                  before.get("classification"), after.get("classification")))
    key0, key1 = contract_primary_key(base), contract_primary_key(proposed)
    if key0 != key1:
        changes.append(Change("primary_key", "PRIMARY_KEY", "BREAKING", key0, key1))
    return changes


def required_bump(changes: list[Change]) -> Literal["major", "minor", "patch"]:
    """Nhận danh sách Change từ phép so hợp đồng.
    Trả major, minor hoặc patch tối thiểu theo thay đổi nghiêm trọng nhất.
    Danh sách rỗng có mức tối thiểu patch.
    Thêm 1 cột optional và sửa 1 mô tả yêu cầu minor, ví dụ 1.4.0 lên 1.5.0.

    Khi bị kẹt, xem docs/PSEUDOCODE.md và Ch4 s32–s44, Ch6 s59–s66 và s95.
    """
    if any(c.classification == "BREAKING" for c in changes):
        return "major"
    if any(c.kind != "DESCRIPTION" for c in changes):
        return "minor"
    return "patch"


def contract_gate(base: Contract, proposed: Contract, migration: Migration | None,
                  trusted_approvals: list[Approval], ownership: Ownership,
                  rows: list[dict[str, object]]) -> CiResult:
    """Nhận base, candidate, migration tùy chọn, registry phê duyệt tin cậy, ownership và các hàng fixture.
    Trả CiResult(decision, reason, fixture_check, changes). decision là PASS hoặc BLOCK.
    reason theo bảng "Thứ tự quyết định" trong docs/CONTRACT_RULES.md. Hai reason khi PASS là
    COMPATIBLE_CHANGE (không tăng major) và MIGRATION_VERIFIED (tăng major).
    fixture_check là SKIPPED khi chưa chạy fixture, PASS hoặc FAIL khi đã chạy.
    version(contract) trả bộ số (major, minor, patch). migration_matches và fixture_valid
    được cấp sẵn trong lib/contracts.py.
    Kiểm hình dạng và phiên bản trước khi kiểm phê duyệt, migration và fixture. Fixture rỗng không xác nhận migration.
    Đổi cột ở 1.5.0 bị BLOCK. Candidate 2.0.0 cần đủ phê duyệt khớp digest và fixture đạt.

    Khi bị kẹt, xem docs/PSEUDOCODE.md và Ch4 s32–s44, Ch6 s59–s66 và s95.
    """
    if (not valid_contract(base) or not valid_contract(proposed)
            or base.document["id"] != proposed.document["id"]):
        return CiResult("BLOCK", "INVALID_CONTRACT")
    changes = classify_changes(base, proposed)
    base_v, new_v = version(base), version(proposed)
    bump = required_bump(changes)
    major_bumped = new_v[0] > base_v[0]
    if bump == "major" and not major_bumped:
        return CiResult("BLOCK", "BREAKING_REQUIRES_MAJOR", "SKIPPED", changes)
    enough = new_v > base_v and (major_bumped or (bump != "major" and (
        bump == "patch" or new_v[:2] > base_v[:2])))
    if not enough:
        return CiResult("BLOCK", "VERSION_BUMP_TOO_SMALL", "SKIPPED", changes)
    if major_bumped:
        # An approval only counts for this exact version and candidate file digest.
        approved = {a.consumer_id for a in trusted_approvals
                    if a.to_version == proposed.document["version"]
                    and a.candidate_sha256 == proposed.sha256}
        if not ownership.required_consumers <= approved:
            return CiResult("BLOCK", "MISSING_CONSUMER_APPROVAL", "SKIPPED", changes)
        if not migration_matches(base, proposed, migration):
            return CiResult("BLOCK", "MIGRATION_MISMATCH", "SKIPPED", changes)
    # Migration is only handed to the fixture check on a major bump.
    if not fixture_valid(proposed, rows, migration if major_bumped else None):
        return CiResult("BLOCK", "FIXTURE_FAILED", "FAIL", changes)
    return CiResult("PASS", "MIGRATION_VERIFIED" if major_bumped else "COMPATIBLE_CHANGE",
                    "PASS", changes)
