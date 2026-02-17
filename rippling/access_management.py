"""
===============================================================================
PROBLEM: Employee Access Management System (Rippling Interview Question)
===============================================================================

Design and implement an Employee Access Management subsystem with three
primary operations:

  grant(employee_id, resource_id, permission, metadata)
    - Grant the given permission on a resource to an employee.
    - metadata includes: granted_by, granted_at, expires_at, reason.
    - Multiple grants may exist for the same (employee, resource) — e.g.,
      different permissions or overlapping grants from different sources.

  revoke(employee_id, resource_id, permission)
    - Revoke a previously granted permission.
    - If the permission came from both a direct grant AND a role, only
      the specified grant type is removed.

  get(employee_id, resource_id)
    - Return the effective permission set for the employee on the resource,
      including provenance information (source: direct / role, expiry, who
      granted it).

KEY REQUIREMENTS:
  - Support direct grants; design allows easy extension to roles/groups.
  - Handle time-bound grants (expired grants are not effective).
  - Respect a defined order of precedence:
      1. Explicit DENY always wins over any ALLOW.
      2. Direct grants take precedence over role grants.
      3. Among same-source grants, latest grant wins.

EXTENSIONS IMPLEMENTED:
  - Role-based grants (roles carry a preset bundle of permissions).
  - Explicit DENY that overrides all ALLOW grants.
  - Full audit trail of every grant/revoke action.

DESIGN PATTERNS:
  1. Composition — Permission, PermissionGrant, Role are separate entities.
  2. Strategy — GrantSource enum lets the engine vary resolution logic.
  3. Observer-like audit — every mutation is logged.

COMPLEXITY:
  | Operation              | Time                | Space   |
  |------------------------|---------------------|---------|
  | grant                  | O(1)                | O(1)    |
  | revoke                 | O(1)                | O(1)    |
  | get (effective perms)  | O(P) P = grants     | O(P)    |
  | check                  | O(P)                | O(1)    |
  | assign_role            | O(R) R = role perms | O(R)    |

===============================================================================
"""

from dataclasses import dataclass, field
from datetime import datetime, timedelta
from typing import Dict, List, Optional, Set
from enum import Enum
from threading import RLock
from collections import defaultdict


# ═══════════════════════════════════════════════════════════════════════════════
# ENUMS & VALUE OBJECTS
# ═══════════════════════════════════════════════════════════════════════════════

class Permission(Enum):
    """Standard permission types."""
    READ = "read"
    WRITE = "write"
    DELETE = "delete"
    ADMIN = "admin"
    EXECUTE = "execute"

    @classmethod
    def from_string(cls, value: str) -> "Permission":
        try:
            return cls(value.lower())
        except ValueError:
            raise ValueError(f"Invalid permission: {value}")


class GrantType(Enum):
    """Whether a grant ALLOWS or DENIES the permission."""
    ALLOW = "allow"
    DENY = "deny"


class GrantSource(Enum):
    """Where the permission came from — used for provenance & precedence."""
    DIRECT = "direct"
    ROLE = "role"
    GROUP = "group"       # extension placeholder
    POLICY = "policy"     # extension placeholder


# Precedence: lower number = higher priority.
# DENY always overrides ALLOW regardless of source.
# Among ALLOWs, DIRECT > ROLE > GROUP > POLICY.
SOURCE_PRECEDENCE: Dict[GrantSource, int] = {
    GrantSource.DIRECT: 0,
    GrantSource.ROLE: 1,
    GrantSource.GROUP: 2,
    GrantSource.POLICY: 3,
}


# ═══════════════════════════════════════════════════════════════════════════════
# DATA MODELS
# ═══════════════════════════════════════════════════════════════════════════════

@dataclass
class PermissionGrant:
    """
    A single permission grant on (employee, resource).

    Why a separate object instead of just a set?
      → We need metadata (who/when/why/expiry) and provenance (source + type).
    """
    permission: Permission
    grant_type: GrantType = GrantType.ALLOW
    source: GrantSource = GrantSource.DIRECT
    granted_by: Optional[str] = None
    granted_at: datetime = field(default_factory=datetime.now)
    expires_at: Optional[datetime] = None
    reason: Optional[str] = None
    source_role: Optional[str] = None  # populated when source == ROLE

    # ── helpers ────────────────────────────────────────────────────────────
    def is_expired(self) -> bool:
        if self.expires_at is None:
            return False
        return datetime.now() > self.expires_at

    def is_effective(self) -> bool:
        return not self.is_expired()

    def to_dict(self) -> dict:
        """Serialize for the get() response."""
        return {
            "permission": self.permission.value,
            "grant_type": self.grant_type.value,
            "source": self.source.value,
            "granted_by": self.granted_by,
            "granted_at": self.granted_at.isoformat(),
            "expires_at": self.expires_at.isoformat() if self.expires_at else None,
            "reason": self.reason,
            "source_role": self.source_role,
        }


@dataclass
class EffectivePermission:
    """
    Resolved view of a single permission after precedence rules.
    Returned by get() so the caller knows *why* a permission is
    allowed/denied.
    """
    permission: Permission
    allowed: bool
    grants: List[PermissionGrant]          # all grants contributing
    resolved_by: Optional[PermissionGrant]  # the winning grant

    def to_dict(self) -> dict:
        return {
            "permission": self.permission.value,
            "allowed": self.allowed,
            "resolved_by": self.resolved_by.to_dict() if self.resolved_by else None,
            "all_grants": [g.to_dict() for g in self.grants],
        }


@dataclass
class AuditEntry:
    """Immutable record of every grant/revoke action."""
    timestamp: datetime
    action: str            # "grant", "revoke", "assign_role", "remove_role"
    employee_id: str
    resource_id: str
    permission: Optional[Permission]
    grant_type: Optional[GrantType] = None
    source: Optional[GrantSource] = None
    performed_by: Optional[str] = None
    detail: Optional[str] = None


# ═══════════════════════════════════════════════════════════════════════════════
# ROLE DEFINITION
# ═══════════════════════════════════════════════════════════════════════════════

@dataclass
class Role:
    """
    A named bundle of permissions.
    Assigning a role to an employee+resource creates PermissionGrants
    with source=ROLE.
    """
    name: str
    permissions: Set[Permission]
    description: str = ""


# Predefined roles (can be loaded from DB / config in production)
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


# ═══════════════════════════════════════════════════════════════════════════════
# CORE ENGINE
# ═══════════════════════════════════════════════════════════════════════════════

class AccessManager:
    """
    Employee Access Management engine.

    Internal storage
    ────────────────
    _grants:  employee_id → resource_id → (permission, source) → PermissionGrant
              ↑ composite key ensures we can have BOTH a direct grant and a role
                grant for the same permission, and revoke them independently.

    _roles:   employee_id → resource_id → set of role names

    Resolution algorithm (get / check)
    ───────────────────────────────────
    1. Collect all non-expired grants for (employee, resource).
    2. Group by permission.
    3. For each permission:
       a. If ANY grant is DENY → permission is denied.
       b. Else if ANY grant is ALLOW → permission is allowed.
       c. The "resolved_by" grant is the one with highest precedence
          (DENY > ALLOW, then by source precedence, then by recency).
    """

    def __init__(self, enable_audit: bool = True):
        # employee_id -> resource_id -> (permission, source) -> PermissionGrant
        self._grants: Dict[str, Dict[str, Dict[tuple, PermissionGrant]]] = defaultdict(
            lambda: defaultdict(dict)
        )
        # employee_id -> resource_id -> set of role names
        self._roles: Dict[str, Dict[str, Set[str]]] = defaultdict(
            lambda: defaultdict(set)
        )
        self._audit_log: List[AuditEntry] = []
        self._enable_audit = enable_audit
        self._lock = RLock()

    # ──────────────────────────────────────────────────────────────────────
    # AUDIT
    # ──────────────────────────────────────────────────────────────────────

    def _audit(self, **kwargs) -> None:
        if self._enable_audit:
            self._audit_log.append(AuditEntry(timestamp=datetime.now(), **kwargs))

    def get_audit_log(
        self,
        employee_id: Optional[str] = None,
        limit: int = 100,
    ) -> List[AuditEntry]:
        with self._lock:
            entries = self._audit_log
            if employee_id:
                entries = [e for e in entries if e.employee_id == employee_id]
            return entries[-limit:]

    # ──────────────────────────────────────────────────────────────────────
    # GRANT
    # ──────────────────────────────────────────────────────────────────────

    def grant(
        self,
        employee_id: str,
        resource_id: str,
        permission: str | Permission,
        *,
        grant_type: str | GrantType = GrantType.ALLOW,
        source: GrantSource = GrantSource.DIRECT,
        granted_by: Optional[str] = None,
        expires_at: Optional[datetime] = None,
        expires_in: Optional[timedelta] = None,
        reason: Optional[str] = None,
        source_role: Optional[str] = None,
    ) -> PermissionGrant:
        """
        Grant (or deny) a permission on a resource to an employee.

        Multiple grants can coexist for the same (employee, resource, permission)
        as long as they come from different sources.

        Returns the created PermissionGrant.
        """
        if isinstance(permission, str):
            permission = Permission.from_string(permission)
        if isinstance(grant_type, str):
            grant_type = GrantType(grant_type.lower())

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

        key = (permission, source)

        with self._lock:
            self._grants[employee_id][resource_id][key] = grant_obj
            self._audit(
                action="grant",
                employee_id=employee_id,
                resource_id=resource_id,
                permission=permission,
                grant_type=grant_type,
                source=source,
                performed_by=granted_by,
                detail=reason,
            )

        return grant_obj

    # ──────────────────────────────────────────────────────────────────────
    # REVOKE
    # ──────────────────────────────────────────────────────────────────────

    def revoke(
        self,
        employee_id: str,
        resource_id: str,
        permission: str | Permission,
        source: GrantSource = GrantSource.DIRECT,
        *,
        revoked_by: Optional[str] = None,
    ) -> bool:
        """
        Revoke a specific (permission, source) grant.

        If the permission was granted both directly AND via a role,
        only the specified source is removed.

        Returns True if something was revoked, False otherwise.
        """
        if isinstance(permission, str):
            permission = Permission.from_string(permission)

        key = (permission, source)

        with self._lock:
            resource_grants = self._grants.get(employee_id, {}).get(resource_id, {})
            if key not in resource_grants:
                return False

            del resource_grants[key]

            # Cleanup empty containers
            if not resource_grants:
                del self._grants[employee_id][resource_id]
            if not self._grants[employee_id]:
                del self._grants[employee_id]

            self._audit(
                action="revoke",
                employee_id=employee_id,
                resource_id=resource_id,
                permission=permission,
                source=source,
                performed_by=revoked_by,
            )
            return True

    # ──────────────────────────────────────────────────────────────────────
    # GET — effective permissions with provenance
    # ──────────────────────────────────────────────────────────────────────

    def get(
        self,
        employee_id: str,
        resource_id: str,
    ) -> Dict[str, EffectivePermission]:
        """
        Return the effective permission set for (employee, resource).

        Resolution rules (order of precedence):
          1. Expired grants are excluded.
          2. An explicit DENY on any source overrides all ALLOWs.
          3. Among ALLOWs, DIRECT > ROLE > GROUP > POLICY.
          4. Same-source ties are broken by recency (latest wins).

        Returns:
            dict mapping permission name → EffectivePermission
        """
        with self._lock:
            resource_grants = self._grants.get(employee_id, {}).get(resource_id, {})

            # Step 1 — collect non-expired grants, grouped by permission
            by_permission: Dict[Permission, List[PermissionGrant]] = defaultdict(list)
            for (_perm, _src), grant_obj in resource_grants.items():
                if grant_obj.is_effective():
                    by_permission[_perm].append(grant_obj)

            # Step 2 — resolve each permission
            result: Dict[str, EffectivePermission] = {}

            for perm, grants in by_permission.items():
                denies = [g for g in grants if g.grant_type == GrantType.DENY]
                allows = [g for g in grants if g.grant_type == GrantType.ALLOW]

                if denies:
                    # DENY wins — pick highest-precedence deny as resolver
                    resolved = self._pick_winner(denies)
                    result[perm.value] = EffectivePermission(
                        permission=perm,
                        allowed=False,
                        grants=grants,
                        resolved_by=resolved,
                    )
                elif allows:
                    resolved = self._pick_winner(allows)
                    result[perm.value] = EffectivePermission(
                        permission=perm,
                        allowed=True,
                        grants=grants,
                        resolved_by=resolved,
                    )

            return result

    def _pick_winner(self, grants: List[PermissionGrant]) -> PermissionGrant:
        """
        Among a list of grants of the same type (all ALLOW or all DENY),
        pick the one with highest precedence.
        """
        return min(
            grants,
            key=lambda g: (SOURCE_PRECEDENCE.get(g.source, 99), -g.granted_at.timestamp()),
        )

    # ──────────────────────────────────────────────────────────────────────
    # CHECK — convenience boolean
    # ──────────────────────────────────────────────────────────────────────

    def check(
        self,
        employee_id: str,
        resource_id: str,
        permission: str | Permission,
    ) -> bool:
        """Quick boolean: does this employee effectively have this permission?"""
        if isinstance(permission, str):
            permission = Permission.from_string(permission)

        effective = self.get(employee_id, resource_id)
        ep = effective.get(permission.value)
        return ep is not None and ep.allowed

    # ──────────────────────────────────────────────────────────────────────
    # ROLE OPERATIONS
    # ──────────────────────────────────────────────────────────────────────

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
        """
        Assign a predefined role, creating ROLE-sourced grants for each
        permission in the role.

        Returns True if the role was newly assigned.
        """
        role_name = role_name.lower()
        if role_name not in PREDEFINED_ROLES:
            raise ValueError(f"Unknown role: {role_name}")

        role = PREDEFINED_ROLES[role_name]

        with self._lock:
            if role_name in self._roles[employee_id][resource_id]:
                return False  # already assigned

            self._roles[employee_id][resource_id].add(role_name)

            for perm in role.permissions:
                self.grant(
                    employee_id,
                    resource_id,
                    perm,
                    source=GrantSource.ROLE,
                    granted_by=assigned_by,
                    expires_at=expires_at,
                    reason=reason or f"Role assignment: {role_name}",
                    source_role=role_name,
                )

            self._audit(
                action="assign_role",
                employee_id=employee_id,
                resource_id=resource_id,
                permission=None,
                performed_by=assigned_by,
                detail=f"Assigned role: {role_name}",
            )
            return True

    def remove_role(
        self,
        employee_id: str,
        resource_id: str,
        role_name: str,
        *,
        removed_by: Optional[str] = None,
    ) -> bool:
        """
        Remove a role and revoke all ROLE-sourced grants that came from it,
        unless the permission is also granted by another still-active role.
        """
        role_name = role_name.lower()
        if role_name not in PREDEFINED_ROLES:
            raise ValueError(f"Unknown role: {role_name}")

        role = PREDEFINED_ROLES[role_name]

        with self._lock:
            if role_name not in self._roles[employee_id][resource_id]:
                return False

            self._roles[employee_id][resource_id].discard(role_name)

            # Permissions still covered by remaining roles
            remaining_perms: Set[Permission] = set()
            for other_role_name in self._roles[employee_id][resource_id]:
                remaining_perms.update(PREDEFINED_ROLES[other_role_name].permissions)

            # Only revoke permissions not covered by other roles
            for perm in role.permissions:
                if perm not in remaining_perms:
                    self.revoke(
                        employee_id,
                        resource_id,
                        perm,
                        source=GrantSource.ROLE,
                        revoked_by=removed_by,
                    )

            self._audit(
                action="remove_role",
                employee_id=employee_id,
                resource_id=resource_id,
                permission=None,
                performed_by=removed_by,
                detail=f"Removed role: {role_name}",
            )
            return True

    def get_roles(self, employee_id: str, resource_id: str) -> Set[str]:
        """Return the set of role names currently assigned."""
        with self._lock:
            return set(self._roles[employee_id][resource_id])

    # ──────────────────────────────────────────────────────────────────────
    # DENY — convenience wrapper
    # ──────────────────────────────────────────────────────────────────────

    def deny(
        self,
        employee_id: str,
        resource_id: str,
        permission: str | Permission,
        *,
        denied_by: Optional[str] = None,
        reason: Optional[str] = None,
    ) -> PermissionGrant:
        """Shorthand to create an explicit DENY grant."""
        return self.grant(
            employee_id,
            resource_id,
            permission,
            grant_type=GrantType.DENY,
            source=GrantSource.DIRECT,
            granted_by=denied_by,
            reason=reason,
        )


# ═══════════════════════════════════════════════════════════════════════════════
# TESTS
# ═══════════════════════════════════════════════════════════════════════════════

def run_tests():
    print("=" * 70)
    print("TEST SUITE: Employee Access Management System")
    print("=" * 70)

    # ──────────────────────────────────────────────────────────────────────
    # Test 1: Basic grant / get / check
    # ──────────────────────────────────────────────────────────────────────
    print("\n" + "-" * 70)
    print("Test 1: Basic grant → get → check")
    print("-" * 70)

    mgr = AccessManager()

    mgr.grant("emp1", "database", "read", granted_by="admin", reason="onboarding")
    mgr.grant("emp1", "database", "write", granted_by="admin")
    mgr.grant("emp1", "api", "read")

    effective = mgr.get("emp1", "database")
    assert "read" in effective and effective["read"].allowed
    assert "write" in effective and effective["write"].allowed
    print(f"  emp1 on database: {set(effective.keys())}")

    assert mgr.check("emp1", "database", "read") is True
    assert mgr.check("emp1", "database", "delete") is False
    print("  check(emp1, database, read)   = True")
    print("  check(emp1, database, delete) = False")
    print("  PASSED")

    # ──────────────────────────────────────────────────────────────────────
    # Test 2: Revoke removes only the targeted grant
    # ──────────────────────────────────────────────────────────────────────
    print("\n" + "-" * 70)
    print("Test 2: Revoke only removes the targeted (permission, source)")
    print("-" * 70)

    mgr.revoke("emp1", "database", "write")
    effective = mgr.get("emp1", "database")
    assert "read" in effective and effective["read"].allowed
    assert "write" not in effective
    print(f"  After revoking write: {set(effective.keys())}")
    print("  PASSED")

    # ──────────────────────────────────────────────────────────────────────
    # Test 3: Time-bound grants expire
    # ──────────────────────────────────────────────────────────────────────
    print("\n" + "-" * 70)
    print("Test 3: Expired grants are not effective")
    print("-" * 70)

    mgr.grant(
        "emp2", "staging", "write",
        granted_by="lead",
        expires_at=datetime(2020, 1, 1),  # already expired
        reason="temporary deploy access",
    )
    mgr.grant("emp2", "staging", "read", granted_by="lead")

    effective = mgr.get("emp2", "staging")
    assert "read" in effective and effective["read"].allowed
    assert "write" not in effective  # expired
    print("  write grant (expired 2020-01-01): NOT effective")
    print("  read grant (no expiry):           effective")
    print("  PASSED")

    # ──────────────────────────────────────────────────────────────────────
    # Test 4: Explicit DENY overrides ALLOW
    # ──────────────────────────────────────────────────────────────────────
    print("\n" + "-" * 70)
    print("Test 4: Explicit DENY overrides ALLOW")
    print("-" * 70)

    mgr.grant("emp3", "prod_db", "write", granted_by="admin")
    mgr.deny("emp3", "prod_db", "write", denied_by="security", reason="audit freeze")

    effective = mgr.get("emp3", "prod_db")
    assert "write" in effective
    assert effective["write"].allowed is False
    assert effective["write"].resolved_by.grant_type == GrantType.DENY
    print("  ALLOW(write, direct) + DENY(write, direct) → denied")
    print(f"  resolved_by: {effective['write'].resolved_by.grant_type.value}")
    print("  PASSED")

    # ──────────────────────────────────────────────────────────────────────
    # Test 5: Role-based grants with provenance
    # ──────────────────────────────────────────────────────────────────────
    print("\n" + "-" * 70)
    print("Test 5: Role assignment creates ROLE-sourced grants")
    print("-" * 70)

    mgr.assign_role("emp4", "project_x", "developer", assigned_by="manager")

    effective = mgr.get("emp4", "project_x")
    assert mgr.check("emp4", "project_x", "read")
    assert mgr.check("emp4", "project_x", "write")
    assert mgr.check("emp4", "project_x", "execute")
    assert not mgr.check("emp4", "project_x", "admin")

    for pname, ep in effective.items():
        print(f"  {pname}: source={ep.resolved_by.source.value}, "
              f"role={ep.resolved_by.source_role}")
    print(f"  Roles: {mgr.get_roles('emp4', 'project_x')}")
    print("  PASSED")

    # ──────────────────────────────────────────────────────────────────────
    # Test 6: Direct grant + role grant coexist; revoking one preserves other
    # ──────────────────────────────────────────────────────────────────────
    print("\n" + "-" * 70)
    print("Test 6: Direct + role grants coexist, independent revoke")
    print("-" * 70)

    mgr.assign_role("emp5", "service_a", "viewer", assigned_by="admin")
    mgr.grant("emp5", "service_a", "read", granted_by="lead", reason="extra access")

    assert mgr.check("emp5", "service_a", "read")
    effective = mgr.get("emp5", "service_a")
    # Both a DIRECT and ROLE grant exist
    assert len(effective["read"].grants) == 2
    print(f"  grants for read: {len(effective['read'].grants)} "
          f"(direct + role)")

    # Revoke only the direct grant
    mgr.revoke("emp5", "service_a", "read", source=GrantSource.DIRECT)

    # Role grant still keeps read alive
    assert mgr.check("emp5", "service_a", "read")
    effective = mgr.get("emp5", "service_a")
    assert len(effective["read"].grants) == 1
    assert effective["read"].resolved_by.source == GrantSource.ROLE
    print("  After revoking DIRECT read → still allowed via ROLE")
    print(f"  resolved_by source: {effective['read'].resolved_by.source.value}")
    print("  PASSED")

    # ──────────────────────────────────────────────────────────────────────
    # Test 7: Precedence — direct grant wins over role grant
    # ──────────────────────────────────────────────────────────────────────
    print("\n" + "-" * 70)
    print("Test 7: Direct grant takes precedence over role grant")
    print("-" * 70)

    mgr.assign_role("emp6", "repo", "editor", assigned_by="admin")
    mgr.grant("emp6", "repo", "read", granted_by="cto", reason="personal grant")

    effective = mgr.get("emp6", "repo")
    # read is granted by both role and direct; direct wins as resolver
    assert effective["read"].resolved_by.source == GrantSource.DIRECT
    print(f"  read resolved_by: {effective['read'].resolved_by.source.value} "
          f"(granted_by={effective['read'].resolved_by.granted_by})")
    print("  PASSED")

    # ──────────────────────────────────────────────────────────────────────
    # Test 8: Remove role — only revokes perms not covered by other roles
    # ──────────────────────────────────────────────────────────────────────
    print("\n" + "-" * 70)
    print("Test 8: Remove role preserves perms covered by other roles")
    print("-" * 70)

    mgr.assign_role("emp7", "service_b", "viewer", assigned_by="admin")
    mgr.assign_role("emp7", "service_b", "editor", assigned_by="admin")

    # editor includes read + write; viewer includes read
    mgr.remove_role("emp7", "service_b", "editor")

    # read should still work (from viewer), write should be gone
    assert mgr.check("emp7", "service_b", "read")
    assert not mgr.check("emp7", "service_b", "write")
    print("  After removing 'editor' (still have 'viewer'):")
    print(f"    read  = {mgr.check('emp7', 'service_b', 'read')}")
    print(f"    write = {mgr.check('emp7', 'service_b', 'write')}")
    print("  PASSED")

    # ──────────────────────────────────────────────────────────────────────
    # Test 9: Provenance metadata in get() response
    # ──────────────────────────────────────────────────────────────────────
    print("\n" + "-" * 70)
    print("Test 9: get() returns full provenance metadata")
    print("-" * 70)

    mgr2 = AccessManager()
    mgr2.grant(
        "emp10", "prod_api", "read",
        granted_by="security_team",
        reason="SOC2 audit requirement",
    )
    mgr2.assign_role("emp10", "prod_api", "developer", assigned_by="engineering_lead")

    effective = mgr2.get("emp10", "prod_api")
    for pname, ep in sorted(effective.items()):
        d = ep.to_dict()
        print(f"  {pname}:")
        print(f"    allowed    = {d['allowed']}")
        print(f"    source     = {d['resolved_by']['source']}")
        print(f"    granted_by = {d['resolved_by']['granted_by']}")
        print(f"    reason     = {d['resolved_by']['reason']}")
        if d['resolved_by']['source_role']:
            print(f"    role       = {d['resolved_by']['source_role']}")
    print("  PASSED")

    # ──────────────────────────────────────────────────────────────────────
    # Test 10: Audit log captures all actions
    # ──────────────────────────────────────────────────────────────────────
    print("\n" + "-" * 70)
    print("Test 10: Audit log")
    print("-" * 70)

    log = mgr.get_audit_log(employee_id="emp1")
    print(f"  emp1 audit entries: {len(log)}")
    for entry in log[:5]:
        print(f"    [{entry.action}] {entry.resource_id}/{entry.permission}")
    print("  PASSED")

    # ──────────────────────────────────────────────────────────────────────
    # Test 11: Edge cases
    # ──────────────────────────────────────────────────────────────────────
    print("\n" + "-" * 70)
    print("Test 11: Edge cases")
    print("-" * 70)

    # Non-existent employee → empty effective set
    assert mgr.get("nobody", "anything") == {}
    print("  get(non-existent employee) = {}")

    # Revoke non-existent → returns False
    assert mgr.revoke("nobody", "anything", "read") is False
    print("  revoke(non-existent) = False")

    # Double grant (same permission + source) → overwrites
    mgr.grant("emp_dup", "res", "read", granted_by="a")
    mgr.grant("emp_dup", "res", "read", granted_by="b")
    eff = mgr.get("emp_dup", "res")
    assert eff["read"].resolved_by.granted_by == "b"
    print("  Double grant overwrites (latest wins)")

    print("  PASSED")

    print("\n" + "=" * 70)
    print("ALL TESTS PASSED")
    print("=" * 70)


# ═══════════════════════════════════════════════════════════════════════════════
# DEMO
# ═══════════════════════════════════════════════════════════════════════════════

def demo():
    print("\n" + "=" * 70)
    print("DEMO: Employee Access Management System")
    print("=" * 70)

    mgr = AccessManager()

    # Scenario: onboarding a new developer with mixed access
    print("\n--- Scenario: Onboard emp_alice on project_zeus ---")

    mgr.assign_role("emp_alice", "project_zeus", "developer", assigned_by="eng_manager")
    print("Assigned role: developer")

    mgr.grant(
        "emp_alice", "project_zeus", "admin",
        granted_by="cto",
        expires_in=timedelta(days=30),
        reason="Temporary admin for migration",
    )
    print("Granted temporary admin (30 days)")

    mgr.deny(
        "emp_alice", "project_zeus", "delete",
        denied_by="security",
        reason="No delete during migration freeze",
    )
    print("Explicit DENY on delete")

    print("\nEffective permissions:")
    effective = mgr.get("emp_alice", "project_zeus")
    for pname in sorted(effective):
        ep = effective[pname]
        status = "ALLOWED" if ep.allowed else "DENIED"
        source = ep.resolved_by.source.value
        extra = ""
        if ep.resolved_by.expires_at:
            extra = f" (expires: {ep.resolved_by.expires_at.strftime('%Y-%m-%d')})"
        if ep.resolved_by.reason:
            extra += f" reason: {ep.resolved_by.reason}"
        print(f"  {pname:10} {status:7} via {source:6}{extra}")

    print(f"\nRoles: {mgr.get_roles('emp_alice', 'project_zeus')}")

    print(f"\nAudit log ({len(mgr.get_audit_log('emp_alice'))} entries):")
    for entry in mgr.get_audit_log("emp_alice"):
        perm_str = entry.permission.value if entry.permission else "-"
        print(f"  [{entry.action:12}] {entry.resource_id} / {perm_str:8} "
              f"by {entry.performed_by or 'system'}")


if __name__ == "__main__":
    run_tests()
    demo()
