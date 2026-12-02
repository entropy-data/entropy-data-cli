"""Shared definition of the portable resource set and its dependency order.

`export`, `import` and `sync` all consume :data:`RESOURCE_ORDER` so they cannot
drift: the same directory names, API paths, identity fields and per-resource
handling flags drive enumeration (export), upsert (import) and orchestration
(sync).

The canonical dependency order is:

    organization-settings -> team-roles -> teams -> tags -> definitions ->
    policies -> dataproduct-types -> output-port-types -> dataproductbuilders ->
    sourcesystems -> certifications -> classification-schemes -> assets ->
    datacontracts -> dataproducts -> example-data -> usecases -> access ->
    semantic-namespaces -> semantic-ontology -> email-templates ->
    organization-features -> customization

Settings that enable something are written before the content, rules that check
writes after it. The feature switches of ``organization-features`` are applied
before the content (see ``FEATURE_POLICY_FIELDS``: the policies among them are held
back), the whole document after it; ``customization`` comes last because it
validates every data product and data contract written while it is in force.

Pruning walks this list in reverse so dependents are removed before their
dependencies.

Three resource shapes:

* Flat — ``/api/{api_path}`` lists the whole organization and
  ``/api/{api_path}/{id}`` addresses one. Artifact: ``<name>/<id>.yaml``.
* Document (``document`` set, with a ``{parent}`` ``api_path``) — one raw-YAML
  document per parent, GET/PUT directly at the expanded path. Enumerated by
  listing the parent. Artifact: ``<name>/<parent_id>.yaml``. Not prunable. Used
  for the semantic ontology: the app imports the whole namespace document in the
  correct internal order (groups before members), so the client needs no
  per-concept ordering of its own. Applying it also provisions the namespace from
  the metadata in the document's root ``custom_properties``, so ``semantic-namespaces``
  writes no artifact of its own (``artifact=False``): it is enumerated to drive the
  ontology export and still pruned, but its identity is the ontology filenames. A
  legacy tree that still carries a ``semantic-namespaces/`` directory is applied as a
  flat resource, unchanged.
* Singleton (``singleton`` set) — one org-level object read/written directly at
  ``/api/{api_path}`` (no id, no list). Artifact: ``<name>/<name>.yaml``. Not
  prunable.
"""

from dataclasses import dataclass

# Persistence bookkeeping that must never be sent back on a PUT. The public API
# does not accept these, and a GET should not surface them, but strip defensively.
AUDIT_FIELDS = ("createdAt", "createdBy", "updatedAt", "updatedBy", "created_at", "updated_at")

# Characters that are invalid in filenames on common filesystems. Mirrors the
# app's OrganizationExportService.sanitizeFilename so the artifacts interchange.
_FILENAME_INVALID = '\\/:*?"<>|'


@dataclass(frozen=True)
class Resource:
    """One copyable resource type.

    name        directory name in the artifact tree and logical key for filters
    api_path    path segment for ``/api/{api_path}`` list/get/put/delete
    id_field    body field holding the stable identity (path id + filename)
    paginated   list follows ``Link: rel="next"`` (``p`` query param)
    detail      GET each item individually for the full body (list is partial)
    strip_members   drop ``members`` before PUT (teams: users are per-instance)
    topo_sort_parents   order writes so a parent is created before its children
    tag_assignments     after PUT, replay ``assignedTags`` via the sub-resource
                        endpoint ``PUT /assets/{id}/assigned-tags/{tagId}``
    parent      name of the parent resource; when set, ``api_path`` is a
                ``{parent}`` template expanded per parent id
    singleton   one org-level object at ``/api/{api_path}`` (no id, no list, not
                prunable) rather than a collection
    document    one raw-YAML document per parent, GET/PUT directly at the expanded
                ``{parent}`` path (not prunable); requires ``parent``
    unset_flag  for a singleton: a boolean field that, when true, means the organization
                has not configured the object yet (the GET shows defaults), so there
                is nothing to copy (``output-port-types``: ``legacy``)
    feature     the ``organization/features`` switch the resource needs; the API answers 404
                while it is off (``usecases``: ``useCasesEnabled``). Off on the source means
                nothing to copy; off on the target is switched on before the writes when the
                applied ``organization-features`` turns it on, and fails the resource otherwise
    fields      for a singleton: the fields that travel; everything else the GET returns stays
                on the instance (``organization-settings``: name, logo, support address, and
                language travel, the vanity URL, host, plan, and SSO do not)
    unset_if    for a singleton: ``(field, value)`` meaning the organization has not configured
                the object (``team-roles``: ``mode`` ``default``), so there is nothing to copy;
                strings compare case-insensitively
    artifact    whether this resource is written to / read from its own directory in
                the artifact tree. ``False`` for a parent whose metadata now travels
                inside its document child (``semantic-namespaces``): it is still listed
                so the child can be enumerated and still pruned, but its identity comes
                from the child's filenames rather than a directory of its own. A legacy
                tree that still carries the directory is applied as before.
    """

    name: str
    api_path: str
    id_field: str = "id"
    paginated: bool = False
    detail: bool = False
    strip_members: bool = False
    topo_sort_parents: bool = False
    tag_assignments: bool = False
    parent: str | None = None
    singleton: bool = False
    document: bool = False
    unset_flag: str | None = None
    feature: str | None = None
    fields: tuple[str, ...] | None = None
    unset_if: tuple[str, object] | None = None
    artifact: bool = True

    def is_unset(self, body: dict) -> bool:
        """Whether a singleton's GET body means "not configured" (nothing of its own to copy)."""
        if self.unset_flag and body.get(self.unset_flag):
            return True
        if self.unset_if:
            key, value = self.unset_if
            actual = body.get(key)
            if isinstance(actual, str) and isinstance(value, str):
                return actual.lower() == value.lower()
            return actual == value
        return False

    def portable(self, body: dict) -> dict:
        """The part of a singleton's body that travels between organizations."""
        if self.fields is None:
            return body
        return {k: body[k] for k in self.fields if k in body}

    def path_for(self, parent_id: str | None = None) -> str:
        """Resolve ``api_path`` for a given parent id (identity for flat resources)."""
        if self.parent is None:
            return self.api_path
        if parent_id is None:
            raise ValueError(f"Resource '{self.name}' is under '{self.parent}' and needs a parent id.")
        return self.api_path.format(parent=parent_id)


# The policies in ``organization/features``: they restrict what later writes may do (managed tags
# only, changes need approval, which consumers an access agreement may have, when access counts as
# granted). ``apply`` writes the other switches before the content and these only after it.
FEATURE_POLICY_FIELDS = (
    "changeProcessMode",
    "managedTagsPolicy",
    "autoApprovePolicy",
    "accessProvisioningPolicy",
    "accessRequestConsumerTypes",
)

RESOURCE_ORDER: list[Resource] = [
    # Org-level singleton: name, logo, support address, and language. The vanity URL, host, plan, and
    # SSO belong to the instance and never travel. Needs PUT /api/organization/settings.
    Resource(
        "organization-settings",
        "organization/settings",
        singleton=True,
        fields=("fullName", "logoUrl", "supportEmailAddress", "language"),
    ),
    # Org-level singleton: custom team roles. Not copied while the source uses the default roles.
    Resource("team-roles", "settings/team-roles", singleton=True, unset_if=("mode", "default")),
    Resource("teams", "teams", paginated=True, strip_members=True, topo_sort_parents=True),
    Resource("tags", "tags", paginated=True),
    Resource("definitions", "definitions", paginated=True),
    Resource("policies", "policies"),
    # Org-level singleton: the whole list of data product types. Applied before the builders and
    # data products that reference the type ids.
    Resource("dataproduct-types", "settings/dataproduct-types", singleton=True),
    # Org-level singleton: the output port types and which of them each data product type offers,
    # so it follows the data product types. Not copied while the source still shows the defaults.
    Resource("output-port-types", "settings/output-port-types", singleton=True, unset_flag="legacy"),
    # References teams and tags by external id, and data product types by id.
    Resource("dataproductbuilders", "dataproductbuilders"),
    Resource("sourcesystems", "sourcesystems", paginated=True),
    Resource("certifications", "certifications"),
    Resource("classification-schemes", "classification-schemes", id_field="externalId"),
    # assets list omits assignedTags and returns a partial body, so fetch each one.
    Resource("assets", "assets", paginated=True, detail=True, tag_assignments=True),
    # datacontracts / dataproducts list endpoints return only top-level fields.
    Resource("datacontracts", "datacontracts", detail=True),
    Resource("dataproducts", "dataproducts", detail=True),
    Resource("example-data", "example-data"),
    # References teams and data products; access agreements cite use cases in info.useCase.
    Resource("usecases", "usecases", paginated=True, feature="useCasesEnabled"),
    Resource("access", "access", paginated=True),
    # Semantics: one artifact per namespace. The whole ontology (concepts + relationships) is copied
    # as one OSI YAML document per namespace via the app's ontology.yaml endpoint, which imports it in
    # the correct internal dependency order and provisions the namespace from the metadata carried in
    # the document's root custom_properties. The namespace is still listed (to enumerate ontologies)
    # and still pruned, but writes no artifact of its own — its identity is the ontology filenames.
    Resource("semantic-namespaces", "semantics/experimental/namespaces", id_field="namespace", artifact=False),
    Resource(
        "semantic-ontology",
        "semantics/experimental/namespaces/{parent}/ontology.yaml",
        parent="semantic-namespaces",
        document=True,
    ),
    # Org-level singleton: every email type with its effective wording per language. The app only
    # stores wording that differs from the built-in text, so the full document round-trips cleanly.
    Resource("email-templates", "settings/email-templates", singleton=True),
    # Org-level singleton. Its switches are applied before the content (apply_dir), the whole
    # document here, after the content: its policies (FEATURE_POLICY_FIELDS), such as a
    # managedTagsPolicy, would otherwise reject tag and asset writes earlier in the same run.
    # Requires the app-side GET/PUT /api/organization/features endpoint (entropy-data#1521).
    Resource("organization-features", "organization/features", singleton=True),
    # Org-level singleton, last: the customization validates every data product and data contract
    # written while it is in force (a required field the source's own content lacks would reject it).
    Resource("customization", "settings/customization", singleton=True),
]

RESOURCE_BY_NAME: dict[str, Resource] = {r.name: r for r in RESOURCE_ORDER}


def sanitize_filename(resource_id: str) -> str:
    """Make a resource id safe as a filename (ids may contain ``/``, ``:`` etc.)."""
    return "".join("_" if c in _FILENAME_INVALID else c for c in resource_id)


def strip_audit_fields(body: dict) -> dict:
    """Return a copy of ``body`` without top-level audit fields."""
    return {k: v for k, v in body.items() if k not in AUDIT_FIELDS}


def select_resources(
    include: list[str] | None = None,
    exclude: list[str] | None = None,
) -> list[Resource]:
    """Filter :data:`RESOURCE_ORDER` by name, preserving dependency order.

    Raises ``ValueError`` naming any unknown resource so a typo in ``--include``
    or ``--exclude`` fails loudly instead of silently copying nothing.
    """
    unknown = sorted({n for n in (include or []) + (exclude or []) if n not in RESOURCE_BY_NAME})
    if unknown:
        known = ", ".join(r.name for r in RESOURCE_ORDER)
        raise ValueError(f"Unknown resource(s): {', '.join(unknown)}. Known resources: {known}")

    result = RESOURCE_ORDER
    if include:
        included = set(include)
        result = [r for r in result if r.name in included]
    if exclude:
        excluded = set(exclude)
        result = [r for r in result if r.name not in excluded]
    return result
