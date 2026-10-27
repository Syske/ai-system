# Java Integration Coding Memory


## [Integration] WeCom Status 4 Cancel Course Flow

Date: 2026-07-06

Priority: P2

Context:

Knowledge-api MQ consumer handling WeCom live status changes. status=4 means the WeCom live was cancelled.

Problem:

The status=4 handling was a TODO stub. The operation log used generic DELETE_COURSE type and hardcoded "system" as the operator instead of the course creator.

Solution:

Extract the status=4 logic into a dedicated handleWxLiveCancelled() method. Use a new DELETE_LIVE_COURSE audit type for differentiated i18n. Read course.createUser/createUserName from BizCourse entity for accurate operator attribution. Add i18n entries for the new audit type.

Lesson:

MQ consumers have no UserHolder context. For audit operations, read the resource creator from the entity itself. Each meaningful audit scenario (e.g., live course deletion) deserves its own AuditTypeEnum value for proper i18n and filtering.

Scope:

- MQ consumer audit operations
- WeCom live course lifecycle management

## knowledge-api i18n messages must be ASCII + \uXXXX escapes

Date: 2026-09-15

Problem:

Station-message i18n text added to `knowledge-web/src/main/resources/i18n/messages*.properties` as raw UTF-8
Chinese rendered as mojibake. These `.properties` files are loaded by `ResourceBundle` (base name
`i18n.messages`), whose default encoding is ISO-8859-1; the project has no `native2ascii` conversion step,
so every non-ASCII character must be written as a Java unicode escape.

Solution:

Write all non-ASCII text as uppercase `\uXXXX` escapes and keep the files pure ASCII (the existing entries in
`messages.properties` / `messages_zh_CN` / `messages_zh_HK` all follow this convention). Parameter placeholders
use `MessageFormat` style `{0}{1}{2}` outside the escapes.

Lesson:

After adding i18n entries, prove them at runtime — load `ResourceBundle.getBundle("i18n.messages", locale)` and
`MessageFormat.format` the value, rather than trusting the file to render correctly in an editor. Raw UTF-8 in a
`.properties` file looks fine in a text editor but breaks at runtime.

Scope:

- knowledge-api i18n resources (`knowledge-web/src/main/resources/i18n/`)
- Any JMS/station-message text routed through `JmsContentParamsVo(I18nMessageKeyEnum, params)`

## knowledge-api Mapper XML must be at `mapper/` top level (non-recursive scan)

Date: 2026-09-18

Problem:

New mapper XML placed in a subdirectory (`knowledge-dao/src/main/resources/mapper/migration/*.xml`) was never
scanned at runtime: `mybatis.mapper-locations = classpath:mapper/*.xml` uses a single `*` (non-recursive), so
every statement in those files stayed unregistered. Symptoms appear only at runtime, as
`org.apache.ibatis.binding.BindingException: Invalid bound statement (not found)` for each custom method,
while unit tests pass because they mock the mapper interfaces.

Solution:

Keep every mapper XML directly under `knowledge-dao/src/main/resources/mapper/` (alongside the ~95 existing
files). Do not introduce feature subdirectories there unless `mapper-locations` is changed to a recursive
pattern in all environments (Apollo + local), which is a config change spread across three environments.

Lesson:

Mapper XML binding is invisible to mocked unit tests, so verify it in a deployed environment — trigger the real
path once and read the service log, or add a lint test asserting the resources directory layout.

Scope:

- knowledge-api `knowledge-dao` mapper resources
- Any new MyBatis mapper XML in this repository

## knowledge-api cross-database table ownership measured on t2 (2026-09-18)

| Table | Database | Evidence |
| --- | --- | --- |
| `biz_course_resource` / `biz_resource_classify` | **enterprise shard** (`coolcollege_enterprise_<eid>`) | default main DB has no `privatization` column; enterprise DB does |
| `upload_resource_monitor` | **default main DB `coolcollege`** | absent in `t2_cool_course` and enterprise DBs |
| `biz_resource_replace_record` | **default main DB `coolcollege`** (has `enterprise_id`) | enterprise DB same-name table has **no** `enterprise_id`; production `BizCourseResourceService#isResourceReplace` calls `DataSourceHelper.reset()` first, then queries |
| `biz_migration_batch(_item)` | **central DB `cool_course`** (t2: `t2_cool_course`) | DDL landing location |

**Discipline**: cross-database reads go through `MigrationResourceReader` uniformly (enterprise shard: `changeToSpecificDataSource(eid)`; default DB: `DataSourceHelper.reset()`), then **restore the caller context** after reading; central DB reads use `changeToPolardb()`. **Never guess the database by table name** — conclude only from three evidence classes: DDL / production call precedent / runtime SQL error.

**Another trap (RPC DTO field shadowing)**: if an RM facade request DTO re-declares a field already present on the platform `BaseRequest` (e.g. `enterpriseId`), serialization writes the same-named field twice and the receiver reads null from the parent class — surfacing as "lost parameter". Guard test: RM `MigrationValidateFacadeImplTest#testBatchRequestDto_NoShadowedBaseFields`.

## Enterprise sharded DB: user/department queries MUST switch to the enterprise DB (2026-09-20, verified)

- `sys_department` in the **default main DB** `coolcollege` has the old schema (15 columns, **no** `name_encrypted`); in the **enterprise shard** `coolcollege_enterprise_<eid>` it has the new schema (25 columns, has `name_encrypted`). Platform user/department services (`usercenter`) query against the **enterprise DB schema**.
- Therefore calling `EnterpriseUserService#selectByPrimaryKeys`, station-letter/department resolution, etc. **must** first call `DataSourceHelper.changeToSpecificDataSource(enterpriseId)`, otherwise the query hits the default main DB → `Unknown column 'name_encrypted'` (looks like a platform bug, but is actually the caller not switching the DB).
- General discipline: **every call site that reads enterprise-domain data (users, departments, course resources, categories) must explicitly switch to the enterprise DB and restore the caller context**; do not assume "the platform service switches the DB internally".

## facade DTO inheriting the platform base class: never redeclare fields + cross-repo publish order (2026-09-20, verified)

- The platform `BaseRequest` (`platform-util`) already declares `Long enterpriseId`; `BaseResult` already declares `success/resultCode/message`.
  A facade/RPC DTO that **redeclares** a same-name same-type field makes Lombok `@Setter/@Getter` generate same-name accessors that **shadow** the parent field →
  **cross-service RPC value loss** (caller set succeeds, callee reads null); neither compilation nor mock unit tests signal it, only runtime exposes it.
- Verified on both sides: KA `UploadByUrlRequest` (D-15) and RM `MigrationValidateBatchRequest` (D-9) both lost parameters for this reason.
- Guard: static test comparing "whether a declared field name appears in the parent (including ancestors)" via reflection (KA `FacadeDtoFieldShadowGuardTest`, RM `MigrationValidateFacadeImplTest#testBatchRequestDto_NoShadowedBaseFields`).
- **Publish order**: after a DTO shape change, **the repo owning the facade must publish first** (provide a new snapshot), then dependents rebuild —
  i.e. "DTO lives in the KA facade → KA publishes first (with the facade snapshot) then RM"; the reverse (DTO in the RM facade) means RM publishes first (same D-9 lesson).

## Feature whitelist (function_black_white_list) evaluation and cache (2026-09-20, verified)

- Entry point: `FunctionBlackWhiteListService#getWhiteTypeIsOpen(eid, type)` (provided by enterprise-manage, called by KA via facade).
  The row lives in the **default main DB** `coolcollege.function_black_white_list` (fields `enterprise_id/type/status`); `status='0'` means **open**.
- **Cache**: Redis hash, key = `ENTERPRISE_WHITE_LIST_<type>`, field = enterprise id, value = status, TTL 86400s;
  the DB is re-sourced only when the key is absent or `TTL < 600s`. ⇒ **after DB changes you MUST `DEL` the key, otherwise the decision stays unchanged for up to 24h** (verified: DB change had no effect while TTL was 82595s).
- The key lives in **db 0** (`cool.common.redis.db=0` / `redis.host.uri ...:6379/0`);
  the same instance also has confusingly similar keys such as `quota.redis.host.uri` (**db 90**) — when parsing config, match `^redis.host.uri` exactly, otherwise you may flush the wrong DB.
- Verification points: the **order** of `516201 MIGRATE_BLACKWHITE_DENIED` (outside whitelist) and `516202` (parameter-level): whitelist evaluation precedes parameter validation (verified: after disabling the whitelist, even an "empty list" returns 516201).

## Cross-bucket copy AccessDenied: check the principal dimension before the key dimension (2026-10-10, verified)

- A document-migration copy from the security bucket to the public bucket failed in production with
  `AliCloudResourceAdapter - copyObject fail ... [ErrorCode]: AccessDenied / PolicyType: ResourceGroupLevelIdentityBasedPolicy / AuthPrincipalType: SubUser / NoPermissionType: ImplicitDeny`.
  The business report framed it as a data-layout problem ("the key must be changed; the DB-stored key has a
  permission problem"), and the first analysis version followed that direction.
- Actual root cause: the target-bucket write was attempted with the SOURCE-storage AK. Authorization binds to the
  calling principal — under cross-account / cross-bucket access, `AccessDenied` is almost always a principal
  authorization gap, not a resource-naming problem; no key-layout change could fix it.
- Evidence: RM `DocOssCopyExecutor#buildSourceAdapter` injects only the source-storage `fullAccessKeyId/Secret`
  into a single OSSClient; `git grep "public\.oss"` across the RM branch finds no public-storage credential
  injection point at all.
- **Discipline**: read `AuthPrincipalType` / `PolicyType` / `NoPermissionType` before trusting the symptom's
  wording. When access to another system's resource fails, first ask "which principal is calling", then maybe
  "what is the resource called". Verify the credential dimension before designing any key change.

## Migration object-key layout is locked by consumer-side string parsing (2026-10-10, verified)

- The migration copies OSS objects security→public keeping the source key unchanged
  (`DocOssCopyExecutor.java:281` — `copyObject(sourceKey, targetBucket, sourceKey)`), but a downstream consumer
  fixes the accepted layout: KA `DocumentService#createDocTranscode` hardcodes the IMM `srcUri` as
  `oss://<bucket>/<documentId>` (`DocumentService.java:375`), and the read side parses `path.split("previewdoc/")[1]`
  (`BizCourseResourceService.java:5251`). The contract (`migration.contracts.md §1.5`) states the srcUri, but no
  runtime assertion and no test covers "reply newPath ≠ resource id".
- **Discipline**: a cross-service "data shape" contract (object-key layout) is not an interface contract — no
  schema, no version, no test; it exists only inside concatenated strings. Changing the target key layout breaks
  consumers silently and deeper than the original failure. Impact analysis for any key change starts by finding
  who parses the current shape out of strings.

## "Object key" requirements: identify which field the key refers to before moving (2026-10-10, verified)

- In the document migration, "the object key" was referred to by three different identifiers:
  `biz_course_resource.id` (Long idWorker), `biz_course_resource.video_id` (the document OSS key, extension
  stripped) and `resource_info._id` (Mongo random string). A contract comment ("the key is the resource id")
  conflated them, and two successive plan revisions built on it were invalidated — first a key-layout change
  (wrong direction), then target key = resourceId (conflicts with the existing videoId naming rule, two rules in
  one bucket).
- Resolution: keep the source key as the target key — on the DB switch `setVideoId` applies only when
  `newVideoId` is non-null (`MigrationSwitchServiceImpl.java:236`) and migration replies never carry it, so
  `video_id` is unchanged by design.
- **Discipline**: "key" is the most per-layer-named word in a cross-system chain. A contract locks field names,
  not business meaning. When ≥2 candidate fields exist, derive the answer from the read-side parsing code
  (`BizCourseResourceService.java:5248-5252`), never from a doc comment.

## [Integration] JMS: checked vs unchecked exceptions hide behind similar API names

Date: 2026-10-15

Priority: P2

Context:

Review judged `LoginNotificationService.senTopicMessage`'s `throws Exception` redundant, on the basis that
`JmsTemplate#convertAndSend` throws Spring's unchecked `JmsException`. Removing it failed to compile.

Problem:

The checked exception came from a *different* API called inside the same catch block:
`ActiveMQTopic#getTopicName()` inherits `javax.jms.Topic#getTopicName() throws JMSException`. Two similarly
named APIs sit on opposite sides of the checked/unchecked divide, so judging from the originally-thrown
method's signature is unsound.

Solution:

`javap` both jars before touching `throws`/try-catch, covering every call inside the block, not only the one
that threw. Replace `getTopicName()` with `ActiveMQDestination#getPhysicalName()` (unchecked, same value for
`ActiveMQTopic`), then restore the three `throws Exception` clauses.

Lesson:

Removing a `throws` or a try-catch is a whole-block judgement. Verify the exception signature of every call
that would become uncovered; never infer from the method that originally threw. Evidence form: `javap` output
per class, recorded in the finding.

Scope:

- Spring JMS + ActiveMQ clients
- Any "remove redundant throws" review comment

## [Integration] Replicate a live-chain data action by reading the chain's actual request parameters, not by designing stricter criteria

Date: 2026-10-27

Priority: P1

Context:

T-077 (bs-integration, commit 09738452) repaired the "cool active x Beisen dimission" population by replicating the live activation chain (doActive). The live chain (BsUserSyncHandler.processEmploymentRecords) fetches only the latest main-job segment (GetServiceInfoByIds, option=LatestEffectiveMainJob) and unconditionally calls DeleteEmploymentRecord on it; users with an existing mapping are routed to UPDATE (BatchUpdateInService) by onActive, which never deletes the residual segment, so that population is never repaired by the real-time chain.

Problem:

A self-designed stricter criterion ("among ALL employment records there is a dimission segment and no in-service segment") never fires: dimissioned users usually still keep historical in-service segments, so the guard swallows the repair (missed repair). Deleting "the first record with lastWorkDate" can touch a historical segment of rehired users.

Root Cause:

The criterion was designed from the full record set plus a combined condition instead of reading the live chain's actual request parameters and per-segment semantics (serviceStatus: 0=in service, 1=employment ended; LatestEffectiveMainJob = latest main-job segment).

Solution:

Mirror the live chain exactly: fetch the latest main-job segment (LatestEffectiveMainJob); skip when that segment is clearly in service (serviceStatus=0, lastWorkDate fallback, missing fields conservatively treated as in service); otherwise delete that segment. Anchor the criterion to the latest segment only, so historical segments of rehired/multi-segment users are never touched; the error surface stays strictly smaller than the live chain, which deletes unconditionally. Verified by 66/66 unit tests green plus a mutation check (inverting isInServiceSegment was captured: 22 run, 8 failures).

Lesson:

Before replicating a live-chain data action, read that chain's actual request parameters and criteria (here: LatestEffectiveMainJob plus unconditional deletion); do not invent stricter criteria from "full records + combined conditions" - in this case stricter criteria meant missed repairs.

Scope:

- bs-integration reconcile state repair (BeisenTenantBizIntegrationServiceImpl)
- Any replication of a third-party live-chain data action