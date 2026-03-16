"""
===============================================================================
Employee Access Management System
===============================================================================

Architecture:
  GrantStore (ABC)         — pure CRUD for grants (no business logic)
  PermissionResolver (ABC) — pure logic: resolve conflicts among grants
  AccessManager            — facade: grant/revoke/get/check, roles, audit

Data objects:
  PermissionGrant          — single grant record
  EffectivePermission      — resolved output of get()
  Role                     — named bundle of permissions
===============================================================================
"""

from abc import ABC, abstractmethod
from collections import defaultdict
from dataclasses import dataclass, field
from datetime import datetime, timedelta
from enum import Enum
from typing import Dict, List, Optional, Set


# ═════════════════════════════════════════════════════════════════════════════
# ENUMS
# ═════════════════════════════════════════════════════════════════════════════

class Permission(Enum):
    READ = "read"
    WRITE = "write"
    DELETE = "delete"
    ADMIN = "admin"
    EXECUTE = "execute"

    @classmethod
    def from_string(cls, value: str) -> "Permission":
        return cls(value.lower())


class GrantType(Enum):
    ALLOW = "allow"
    DENY = "deny"


class GrantSource(Enum):
    DIRECT = "direct"
    ROLE = "role"
    GROUP = "group"
    POLICY = "policy"


SOURCE_PRECEDENCE: Dict[GrantSource, int] = {
    GrantSource.DIRECT: 0,
    GrantSource.ROLE: 1,
    GrantSource.GROUP: 2,
    GrantSource.POLICY: 3,
}


# ═════════════════════════════════════════════════════════════════════════════
# DATA MODELS
# ═════════════════════════════════════════════════════════════════════════════

@dataclass
class PermissionGrant:
    permission: Permission
    grant_type: GrantType = GrantType.ALLOW
    source: GrantSource = GrantSource.DIRECT
    granted_by: Optional[str] = None
    granted_at: datetime = field(default_factory=datetime.now)
    expires_at: Optional[datetime] = None
    reason: Optional[str] = None
    source_role: Optional[str] = None

    def is_expired(self) -> bool:
        return self.expires_at is not None and datetime.now() > self.expires_at

    def is_effective(self) -> bool:
        return not self.is_expired()


@dataclass
class EffectivePermission:
    permission: Permission
    allowed: bool
    grants: List[PermissionGrant]
    resolved_by: Optional[PermissionGrant]


@dataclass
class Role:
    name: str
    permissions: Set[Permission]
    description: str = ""


PREDEFINED_ROLES: Dict[str, Role] = {
    "viewer": Role("viewer", {Permission.READ}, "Read-only access"),
    "editor": Role("editor", {Permission.READ, Permission.WRITE}, "Read and write"),
    "admin": Role(
        "admin",
        {Permission.READ, Permission.WRITE, Permission.DELETE, Permission.ADMIN},
        "Full administrative access",
    ),
    "developer": Role(
        "developer",
        {Permission.READ, Permission.WRITE, Permission.EXECUTE},
        "Developer access with execute",
    ),
}


# ═════════════════════════════════════════════════════════════════════════════
# GRANT STORE — pure CRUD, no business logic
# ═════════════════════════════════════════════════════════════════════════════

class GrantStore(ABC):
    """Interface for grant storage. Swap InMemory for DB/Redis later."""

    @abstractmethod
    def add(self, employee_id: str, resource_id: str, grant: PermissionGrant) -> None:
        ...

    @abstractmethod
    def remove(
        self, employee_id: str, resource_id: str,
        permission: Permission, source: GrantSource,
    ) -> bool:
        ...

    @abstractmethod
    def get_grants(self, employee_id: str, resource_id: str) -> List[PermissionGrant]:
        ...


class InMemoryGrantStore(GrantStore):
    """
    Storage: employee_id -> resource_id -> (permission, source) -> PermissionGrant

    The (permission, source) composite key lets DIRECT and ROLE grants for the
    same permission coexist and be revoked independently.
    """

    def __init__(self):
        self._data: Dict[str, Dict[str, Dict[tuple, PermissionGrant]]] = defaultdict(
            lambda: defaultdict(dict)
        )

    def add(self, employee_id: str, resource_id: str, grant: PermissionGrant) -> None:
        key = (grant.permission, grant.source)
        self._data[employee_id][resource_id][key] = grant

    def remove(
        self, employee_id: str, resource_id: str,
        permission: Permission, source: GrantSource,
    ) -> bool:
        resource_grants = self._data.get(employee_id, {}).get(resource_id, {})
        key = (permission, source)
        if key not in resource_grants:
            return False

        del resource_grants[key]

        if not resource_grants:
            del self._data[employee_id][resource_id]
        if not self._data[employee_id]:
            del self._data[employee_id]

        return True

    def get_grants(self, employee_id: str, resource_id: str) -> List[PermissionGrant]:
        return list(self._data.get(employee_id, {}).get(resource_id, {}).values())


# ═════════════════════════════════════════════════════════════════════════════
# PERMISSION RESOLVER — pure logic, no storage awareness
# ═════════════════════════════════════════════════════════════════════════════

class PermissionResolver(ABC):
    """
    Strategy interface: given a flat list of grants, produce effective permissions.
    Swap DenyWinsResolver for MostPermissiveResolver, etc.
    """

    @abstractmethod
    def resolve(self, grants: List[PermissionGrant]) -> Dict[str, EffectivePermission]:
        ...


class DenyWinsResolver(PermissionResolver):
    """
    Resolution rules:
      1. Expired grants are excluded.
      2. DENY on any source overrides all ALLOWs for that permission.
      3. Among ALLOWs, DIRECT > ROLE > GROUP > POLICY (source precedence).
      4. Same-source ties broken by recency (latest granted_at wins).
    """

    def resolve(self, grants: List[PermissionGrant]) -> Dict[str, EffectivePermission]:
        effective_grants = [g for g in grants if g.is_effective()]

        by_permission: Dict[Permission, List[PermissionGrant]] = defaultdict(list)
        for g in effective_grants:
            by_permission[g.permission].append(g)

        result: Dict[str, EffectivePermission] = {}

        for perm, perm_grants in by_permission.items():
            denies = [g for g in perm_grants if g.grant_type == GrantType.DENY]
            allows = [g for g in perm_grants if g.grant_type == GrantType.ALLOW]

            if denies:
                winner = self._pick_winner(denies)
                result[perm.value] = EffectivePermission(
                    permission=perm, allowed=False,
                    grants=perm_grants, resolved_by=winner,
                )
            elif allows:
                winner = self._pick_winner(allows)
                result[perm.value] = EffectivePermission(
                    permission=perm, allowed=True,
                    grants=perm_grants, resolved_by=winner,
                )

        return result

    def _pick_winner(self, grants: List[PermissionGrant]) -> PermissionGrant:
        return min(
            grants,
            key=lambda g: (
                SOURCE_PRECEDENCE.get(g.source, 99),
                -g.granted_at.timestamp(),
            ),
        )


# ═════════════════════════════════════════════════════════════════════════════
# ACCESS MANAGER — facade
# ═════════════════════════════════════════════════════════════════════════════

class AccessManager:
    """
    Facade that ties together storage, resolution, and role orchestration.
    Inject any GrantStore or PermissionResolver implementation.
    """

    def __init__(
        self,
        store: Optional[GrantStore] = None,
        resolver: Optional[PermissionResolver] = None,
    ):
        self._store = store or InMemoryGrantStore()
        self._resolver = resolver or DenyWinsResolver()
        self._roles: Dict[str, Dict[str, Set[str]]] = defaultdict(
            lambda: defaultdict(set)
        )

    # ── GRANT ────────────────────────────────────────────────────────────

    def grant(
        self,
        employee_id: str,
        resource_id: str,
        permission: str | Permission,
        *,
        grant_type: GrantType = GrantType.ALLOW,
        source: GrantSource = GrantSource.DIRECT,
        granted_by: Optional[str] = None,
        expires_at: Optional[datetime] = None,
        expires_in: Optional[timedelta] = None,
        reason: Optional[str] = None,
        source_role: Optional[str] = None,
    ) -> PermissionGrant:
        if isinstance(permission, str):
            permission = Permission.from_string(permission)
        if expires_in and not expires_at:
            expires_at = datetime.now() + expires_in

        grant_obj = PermissionGrant(
            permission=permission,
            grant_type=grant_type,
            source=source,
            granted_by=granted_by,
            expires_at=expires_at,
            reason=reason,
            source_role=source_role,
        )
        self._store.add(employee_id, resource_id, grant_obj)
        return grant_obj

    # ── REVOKE ───────────────────────────────────────────────────────────

    def revoke(
        self,
        employee_id: str,
        resource_id: str,
        permission: str | Permission,
        source: GrantSource = GrantSource.DIRECT,
    ) -> bool:
        if isinstance(permission, str):
            permission = Permission.from_string(permission)
        return self._store.remove(employee_id, resource_id, permission, source)

    # ── GET (effective permissions) ──────────────────────────────────────

    def get(self, employee_id: str, resource_id: str) -> Dict[str, EffectivePermission]:
        grants = self._store.get_grants(employee_id, resource_id)
        return self._resolver.resolve(grants)

    # ── CHECK (convenience boolean) ──────────────────────────────────────

    def check(self, employee_id: str, resource_id: str, permission: str | Permission) -> bool:
        if isinstance(permission, str):
            permission = Permission.from_string(permission)
        effective = self.get(employee_id, resource_id)
        ep = effective.get(permission.value)
        return ep is not None and ep.allowed

    # ── DENY (convenience wrapper) ───────────────────────────────────────

    def deny(
        self,
        employee_id: str,
        resource_id: str,
        permission: str | Permission,
        *,
        denied_by: Optional[str] = None,
        reason: Optional[str] = None,
    ) -> PermissionGrant:
        return self.grant(
            employee_id, resource_id, permission,
            grant_type=GrantType.DENY, source=GrantSource.DIRECT,
            granted_by=denied_by, reason=reason,
        )

    # ── ROLE OPERATIONS ──────────────────────────────────────────────────

    def assign_role(
        self,
        employee_id: str,
        resource_id: str,
        role_name: str,
        *,
        assigned_by: Optional[str] = None,
        expires_at: Optional[datetime] = None,
        reason: Optional[str] = None,
    ) -> bool:
        role_name = role_name.lower()
        if role_name not in PREDEFINED_ROLES:
            raise ValueError(f"Unknown role: {role_name}")

        if role_name in self._roles[employee_id][resource_id]:
            return False

        self._roles[employee_id][resource_id].add(role_name)
        role = PREDEFINED_ROLES[role_name]

        for perm in role.permissions:
            self.grant(
                employee_id, resource_id, perm,
                source=GrantSource.ROLE,
                granted_by=assigned_by,
                expires_at=expires_at,
                reason=reason or f"Role assignment: {role_name}",
                source_role=role_name,
            )
        return True

    def remove_role(
        self,
        employee_id: str,
        resource_id: str,
        role_name: str,
    ) -> bool:
        role_name = role_name.lower()
        if role_name not in PREDEFINED_ROLES:
            raise ValueError(f"Unknown role: {role_name}")

        if role_name not in self._roles[employee_id][resource_id]:
            return False

        self._roles[employee_id][resource_id].discard(role_name)
        role = PREDEFINED_ROLES[role_name]

        remaining_perms: Set[Permission] = set()
        for other in self._roles[employee_id][resource_id]:
            remaining_perms.update(PREDEFINED_ROLES[other].permissions)

        for perm in role.permissions:
            if perm not in remaining_perms:
                self.revoke(employee_id, resource_id, perm, source=GrantSource.ROLE)

        return True

    def get_roles(self, employee_id: str, resource_id: str) -> Set[str]:
        return set(self._roles[employee_id][resource_id])


# ═════════════════════════════════════════════════════════════════════════════
# TESTS
# ═════════════════════════════════════════════════════════════════════════════

def run_tests():
    print("=" * 70)
    print("TEST SUITE: Employee Access Management System")
    print("=" * 70)

    # Test 1: Basic grant / get / check
    print("\n--- Test 1: Basic grant -> get -> check ---")
    mgr = AccessManager()

    mgr.grant("emp1", "database", "read", granted_by="admin", reason="onboarding")
    mgr.grant("emp1", "database", "write", granted_by="admin")
    mgr.grant("emp1", "api", "read")

    effective = mgr.get("emp1", "database")
    assert "read" in effective and effective["read"].allowed
    assert "write" in effective and effective["write"].allowed
    assert mgr.check("emp1", "database", "read") is True
    assert mgr.check("emp1", "database", "delete") is False
    print("  PASSED")

    # Test 2: Revoke removes only the targeted grant
    print("\n--- Test 2: Revoke only removes the targeted (permission, source) ---")
    mgr.revoke("emp1", "database", "write")
    effective = mgr.get("emp1", "database")
    assert "read" in effective and effective["read"].allowed
    assert "write" not in effective
    print("  PASSED")

    # Test 3: Expired grants are not effective
    print("\n--- Test 3: Expired grants are not effective ---")
    mgr.grant(
        "emp2", "staging", "write", granted_by="lead",
        expires_at=datetime(2020, 1, 1), reason="temporary deploy access",
    )
    mgr.grant("emp2", "staging", "read", granted_by="lead")
    effective = mgr.get("emp2", "staging")
    assert "read" in effective and effective["read"].allowed
    assert "write" not in effective
    print("  PASSED")

    # Test 4: DENY overrides ALLOW
    print("\n--- Test 4: Explicit DENY overrides ALLOW ---")
    mgr.grant("emp3", "prod_db", "write", granted_by="admin")
    mgr.deny("emp3", "prod_db", "write", denied_by="security", reason="audit freeze")
    effective = mgr.get("emp3", "prod_db")
    assert "write" in effective
    assert effective["write"].allowed is False
    assert effective["write"].resolved_by.grant_type == GrantType.DENY
    print("  PASSED")

    # Test 5: Role-based grants
    print("\n--- Test 5: Role assignment creates ROLE-sourced grants ---")
    mgr.assign_role("emp4", "project_x", "developer", assigned_by="manager")
    assert mgr.check("emp4", "project_x", "read")
    assert mgr.check("emp4", "project_x", "write")
    assert mgr.check("emp4", "project_x", "execute")
    assert not mgr.check("emp4", "project_x", "admin")
    print("  PASSED")

    # Test 6: Direct + role grants coexist, independent revoke
    print("\n--- Test 6: Direct + role grants coexist, independent revoke ---")
    mgr.assign_role("emp5", "service_a", "viewer", assigned_by="admin")
    mgr.grant("emp5", "service_a", "read", granted_by="lead", reason="extra access")
    assert mgr.check("emp5", "service_a", "read")
    effective = mgr.get("emp5", "service_a")
    assert len(effective["read"].grants) == 2

    mgr.revoke("emp5", "service_a", "read", source=GrantSource.DIRECT)
    assert mgr.check("emp5", "service_a", "read")
    effective = mgr.get("emp5", "service_a")
    assert len(effective["read"].grants) == 1
    assert effective["read"].resolved_by.source == GrantSource.ROLE
    print("  PASSED")

    # Test 7: Direct grant takes precedence over role grant
    print("\n--- Test 7: Direct grant takes precedence over role grant ---")
    mgr.assign_role("emp6", "repo", "editor", assigned_by="admin")
    mgr.grant("emp6", "repo", "read", granted_by="cto", reason="personal grant")
    effective = mgr.get("emp6", "repo")
    assert effective["read"].resolved_by.source == GrantSource.DIRECT
    print("  PASSED")

    # Test 8: Remove role preserves perms covered by other roles
    print("\n--- Test 8: Remove role preserves perms from other roles ---")
    mgr.assign_role("emp7", "service_b", "viewer", assigned_by="admin")
    mgr.assign_role("emp7", "service_b", "editor", assigned_by="admin")
    mgr.remove_role("emp7", "service_b", "editor")
    assert mgr.check("emp7", "service_b", "read")
    assert not mgr.check("emp7", "service_b", "write")
    print("  PASSED")

    # Test 9: Edge cases
    print("\n--- Test 9: Edge cases ---")
    assert mgr.get("nobody", "anything") == {}
    assert mgr.revoke("nobody", "anything", "read") is False

    mgr.grant("emp_dup", "res", "read", granted_by="a")
    mgr.grant("emp_dup", "res", "read", granted_by="b")
    eff = mgr.get("emp_dup", "res")
    assert eff["read"].resolved_by.granted_by == "b"
    print("  PASSED")

    # Test 10: Swapping resolver (prove Strategy works)
    print("\n--- Test 10: Custom resolver (MostPermissive — ALLOW wins over DENY) ---")

    class MostPermissiveResolver(PermissionResolver):
        def resolve(self, grants):
            effective = [g for g in grants if g.is_effective()]
            by_perm: Dict[Permission, List[PermissionGrant]] = defaultdict(list)
            for g in effective:
                by_perm[g.permission].append(g)

            result = {}
            for perm, pg in by_perm.items():
                allows = [g for g in pg if g.grant_type == GrantType.ALLOW]
                if allows:
                    result[perm.value] = EffectivePermission(
                        permission=perm, allowed=True,
                        grants=pg, resolved_by=allows[0],
                    )
                else:
                    result[perm.value] = EffectivePermission(
                        permission=perm, allowed=False,
                        grants=pg, resolved_by=pg[0],
                    )
            return result

    permissive_mgr = AccessManager(resolver=MostPermissiveResolver())
    permissive_mgr.grant("e1", "r1", "write", granted_by="admin", source=GrantSource.ROLE)
    permissive_mgr.grant(
        "e1", "r1", "write", grant_type=GrantType.DENY,
        source=GrantSource.DIRECT, granted_by="sec",
    )
    # Under DenyWins this would be denied; under MostPermissive the ALLOW wins
    assert permissive_mgr.check("e1", "r1", "write") is True
    print("  PASSED (ALLOW[role] + DENY[direct] -> allowed under MostPermissive)")

    print("\n" + "=" * 70)
    print("ALL TESTS PASSED")
    print("=" * 70)


if __name__ == "__main__":
    run_tests()
