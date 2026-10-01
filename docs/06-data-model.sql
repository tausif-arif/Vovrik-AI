-- =============================================================================
-- Canonical data model.
--
-- GENERATED FILE. Do not edit by hand.
--   source:    backend/app/models/*.py
--   regenerate: uv run python -m scripts.dump_schema > docs/06-data-model.sql
--
-- The ORM models are the source of truth. This file, and the Alembic migrations
-- generated from the same models, are both derived from them.
--
-- Schema note: tables live in the environment's own schema (DB_SCHEMA, sa_core
-- in development), not in public. Emitted here unqualified; migrations run with
-- `SET LOCAL search_path` so they resolve to that schema.
--
-- Extensions live in public so every environment can use them:
--   pgcrypto -> gen_random_uuid()   pg_trgm -> gin_trgm_ops (name/synonym search)
--
-- Row Level Security is not in this file: it is a separate migration
-- (alembic/versions/0002_row_level_security.py, the executable copy of
-- docs/07-rls.sql) because it references `app.current_tenant_id()` and is
-- applied after the tables exist.
-- =============================================================================

CREATE TABLE "user" (
	id UUID DEFAULT gen_random_uuid() NOT NULL, 
	email VARCHAR(320) NOT NULL, 
	password_hash VARCHAR(255) NOT NULL, 
	display_name VARCHAR(255) NOT NULL, 
	is_internal_admin BOOLEAN DEFAULT 'false' NOT NULL, 
	is_active BOOLEAN DEFAULT 'true' NOT NULL, 
	failed_login_count INTEGER DEFAULT '0' NOT NULL, 
	locked_until TIMESTAMP WITH TIME ZONE, 
	last_login_at TIMESTAMP WITH TIME ZONE, 
	created_at TIMESTAMP WITH TIME ZONE DEFAULT now() NOT NULL, 
	updated_at TIMESTAMP WITH TIME ZONE DEFAULT now() NOT NULL, 
	CONSTRAINT pk_user PRIMARY KEY (id)
);

CREATE UNIQUE INDEX uq_user_email_lower ON "user" (lower(email));

CREATE TABLE vertical_pack (
	slug VARCHAR(64) NOT NULL, 
	version INTEGER DEFAULT '1' NOT NULL, 
	name VARCHAR(128) NOT NULL, 
	definition JSONB DEFAULT '{}' NOT NULL, 
	is_active BOOLEAN DEFAULT 'true' NOT NULL, 
	created_at TIMESTAMP WITH TIME ZONE DEFAULT now() NOT NULL, 
	CONSTRAINT pk_vertical_pack PRIMARY KEY (slug), 
	CONSTRAINT uq_vertical_pack_slug_version UNIQUE (slug, version)
);

CREATE TABLE password_reset_request (
	id UUID DEFAULT gen_random_uuid() NOT NULL, 
	user_id UUID NOT NULL, 
	token_hash VARCHAR(64) NOT NULL, 
	expires_at TIMESTAMP WITH TIME ZONE NOT NULL, 
	used_at TIMESTAMP WITH TIME ZONE, 
	created_at TIMESTAMP WITH TIME ZONE DEFAULT now() NOT NULL, 
	CONSTRAINT pk_password_reset_request PRIMARY KEY (id), 
	CONSTRAINT fk_password_reset_request_user_id_user FOREIGN KEY(user_id) REFERENCES "user" (id) ON DELETE CASCADE
);

CREATE UNIQUE INDEX ix_password_reset_token_hash ON password_reset_request (token_hash);

CREATE TABLE tenant (
	id UUID DEFAULT gen_random_uuid() NOT NULL, 
	slug VARCHAR(64) NOT NULL, 
	name VARCHAR(255) NOT NULL, 
	vertical_pack_slug VARCHAR(64) NOT NULL, 
	status VARCHAR(16) DEFAULT 'active' NOT NULL, 
	timezone VARCHAR(64) DEFAULT 'Asia/Kolkata' NOT NULL, 
	default_locale VARCHAR(8) DEFAULT 'en' NOT NULL, 
	supported_locales VARCHAR(8)[] DEFAULT ARRAY['en','hi'] NOT NULL, 
	kill_switch BOOLEAN DEFAULT 'false' NOT NULL, 
	chat_retention_days INTEGER DEFAULT '90' NOT NULL, 
	rate_limit_per_ip_per_min INTEGER DEFAULT '60' NOT NULL, 
	rate_limit_per_session_per_min INTEGER DEFAULT '30' NOT NULL, 
	daily_token_budget INTEGER DEFAULT '20000000' NOT NULL, 
	monthly_conversation_quota INTEGER DEFAULT '1000000' NOT NULL, 
	max_agent_steps INTEGER DEFAULT '6' NOT NULL, 
	settings JSONB DEFAULT '{}' NOT NULL, 
	deleted_at TIMESTAMP WITH TIME ZONE, 
	created_at TIMESTAMP WITH TIME ZONE DEFAULT now() NOT NULL, 
	updated_at TIMESTAMP WITH TIME ZONE DEFAULT now() NOT NULL, 
	CONSTRAINT pk_tenant PRIMARY KEY (id), 
	CONSTRAINT ck_tenant_status_valid CHECK (status IN ('onboarding','active','paused','archived')), 
	CONSTRAINT uq_tenant_slug UNIQUE (slug), 
	CONSTRAINT fk_tenant_vertical_pack_slug_vertical_pack FOREIGN KEY(vertical_pack_slug) REFERENCES vertical_pack (slug)
);

CREATE TABLE api_key (
	id UUID DEFAULT gen_random_uuid() NOT NULL, 
	tenant_id UUID NOT NULL, 
	key_type VARCHAR(16) NOT NULL, 
	key_prefix VARCHAR(32) NOT NULL, 
	secret_hash VARCHAR(64) NOT NULL, 
	scopes VARCHAR(64)[] DEFAULT '{}' NOT NULL, 
	label VARCHAR(255), 
	is_active BOOLEAN DEFAULT 'true' NOT NULL, 
	created_at TIMESTAMP WITH TIME ZONE DEFAULT now() NOT NULL, 
	last_used_at TIMESTAMP WITH TIME ZONE, 
	revoked_at TIMESTAMP WITH TIME ZONE, 
	expires_at TIMESTAMP WITH TIME ZONE, 
	CONSTRAINT pk_api_key PRIMARY KEY (id), 
	CONSTRAINT ck_api_key_key_type_valid CHECK (key_type IN ('widget_public','server')), 
	CONSTRAINT uq_api_key_key_prefix UNIQUE (key_prefix), 
	CONSTRAINT fk_api_key_tenant_id_tenant FOREIGN KEY(tenant_id) REFERENCES tenant (id) ON DELETE CASCADE
);

CREATE INDEX ix_api_key_prefix_active ON api_key (key_prefix) WHERE is_active;

CREATE TABLE audit_log (
	id UUID DEFAULT gen_random_uuid() NOT NULL, 
	actor_user_id UUID, 
	tenant_id UUID, 
	action VARCHAR(64) NOT NULL, 
	target_type VARCHAR(64), 
	target_id VARCHAR(255), 
	before JSONB, 
	after JSONB, 
	ip_hash VARCHAR(64), 
	user_agent TEXT, 
	created_at TIMESTAMP WITH TIME ZONE DEFAULT now() NOT NULL, 
	CONSTRAINT pk_audit_log PRIMARY KEY (id), 
	CONSTRAINT fk_audit_log_actor_user_id_user FOREIGN KEY(actor_user_id) REFERENCES "user" (id) ON DELETE SET NULL, 
	CONSTRAINT fk_audit_log_tenant_id_tenant FOREIGN KEY(tenant_id) REFERENCES tenant (id) ON DELETE CASCADE
);

CREATE INDEX ix_audit_log_action ON audit_log (action, created_at);

CREATE INDEX ix_audit_log_actor ON audit_log (actor_user_id, created_at);

CREATE INDEX ix_audit_log_tenant ON audit_log (tenant_id, created_at);

CREATE TABLE catalog_item (
	id UUID DEFAULT gen_random_uuid() NOT NULL, 
	tenant_id UUID NOT NULL, 
	entity_type VARCHAR(64) NOT NULL, 
	external_ref VARCHAR(255), 
	slug VARCHAR(255) NOT NULL, 
	name VARCHAR(255) NOT NULL, 
	headline VARCHAR(512), 
	description TEXT, 
	attributes JSONB DEFAULT '{}' NOT NULL, 
	price_state VARCHAR(16) DEFAULT 'unknown' NOT NULL, 
	price_min NUMERIC(12, 2), 
	price_max NUMERIC(12, 2), 
	currency VARCHAR(3), 
	price_as_of TIMESTAMP WITH TIME ZONE, 
	availability_state VARCHAR(16) DEFAULT 'unknown' NOT NULL, 
	contact JSONB DEFAULT '{}' NOT NULL, 
	location JSONB DEFAULT '{}' NOT NULL, 
	media JSONB DEFAULT '[]' NOT NULL, 
	search_text TEXT, 
	source JSONB DEFAULT '{}' NOT NULL, 
	status VARCHAR(16) DEFAULT 'active' NOT NULL, 
	is_published BOOLEAN DEFAULT 'true' NOT NULL, 
	embedding_state VARCHAR(16) DEFAULT 'pending' NOT NULL, 
	embedding_version INTEGER, 
	created_at TIMESTAMP WITH TIME ZONE DEFAULT now() NOT NULL, 
	updated_at TIMESTAMP WITH TIME ZONE DEFAULT now() NOT NULL, 
	CONSTRAINT pk_catalog_item PRIMARY KEY (id), 
	CONSTRAINT ck_catalog_item_price_state_valid CHECK (price_state IN ('live','on_request','unknown','stale')), 
	CONSTRAINT ck_catalog_item_availability_state_valid CHECK (availability_state IN ('available','limited','unavailable','unknown')), 
	CONSTRAINT ck_catalog_item_status_valid CHECK (status IN ('active','draft','archived')), 
	CONSTRAINT ck_catalog_item_embedding_state_valid CHECK (embedding_state IN ('pending','indexed','stale','failed')), 
	CONSTRAINT uq_catalog_item_tenant_id_slug UNIQUE (tenant_id, slug), 
	CONSTRAINT fk_catalog_item_tenant_id_tenant FOREIGN KEY(tenant_id) REFERENCES tenant (id) ON DELETE CASCADE
);

CREATE INDEX ix_catalog_item_attributes_gin ON catalog_item USING gin (attributes jsonb_path_ops);

CREATE INDEX ix_catalog_item_embedding_state ON catalog_item (tenant_id, embedding_state) WHERE is_published;

CREATE INDEX ix_catalog_item_name_trgm ON catalog_item USING gin (name gin_trgm_ops);

CREATE INDEX ix_catalog_item_tenant_type_status ON catalog_item (tenant_id, entity_type, status) WHERE is_published;

CREATE UNIQUE INDEX uq_catalog_item_external_ref ON catalog_item (tenant_id, entity_type, external_ref) WHERE external_ref IS NOT NULL;

CREATE TABLE conversation (
	id UUID DEFAULT gen_random_uuid() NOT NULL, 
	tenant_id UUID NOT NULL, 
	session_id VARCHAR(128) NOT NULL, 
	channel VARCHAR(16) DEFAULT 'widget' NOT NULL, 
	visitor_hash VARCHAR(64), 
	locale VARCHAR(8) DEFAULT 'en' NOT NULL, 
	vertical_pack_slug VARCHAR(64) NOT NULL, 
	state JSONB DEFAULT '{}' NOT NULL, 
	rolling_summary TEXT, 
	summary_upto_message_id UUID, 
	message_count INTEGER DEFAULT '0' NOT NULL, 
	lead_id UUID, 
	feedback_state VARCHAR(16) DEFAULT 'none' NOT NULL, 
	last_activity_at TIMESTAMP WITH TIME ZONE DEFAULT now() NOT NULL, 
	closed_at TIMESTAMP WITH TIME ZONE, 
	created_at TIMESTAMP WITH TIME ZONE DEFAULT now() NOT NULL, 
	CONSTRAINT pk_conversation PRIMARY KEY (id), 
	CONSTRAINT ck_conversation_channel_valid CHECK (channel IN ('widget','hosted_page','whatsapp','webview','internal')), 
	CONSTRAINT ck_conversation_feedback_state_valid CHECK (feedback_state IN ('none','offered','submitted','declined')), 
	CONSTRAINT uq_conversation_tenant_id_session_id UNIQUE (tenant_id, session_id), 
	CONSTRAINT fk_conversation_tenant_id_tenant FOREIGN KEY(tenant_id) REFERENCES tenant (id) ON DELETE CASCADE
);

CREATE INDEX ix_conversation_activity ON conversation (tenant_id, last_activity_at);

CREATE INDEX ix_conversation_open ON conversation (tenant_id, last_activity_at) WHERE closed_at IS NULL AND feedback_state = 'none';

CREATE TABLE domain_profile (
	id UUID DEFAULT gen_random_uuid() NOT NULL, 
	tenant_id UUID NOT NULL, 
	version INTEGER NOT NULL, 
	content TEXT NOT NULL, 
	summary JSONB DEFAULT '{}' NOT NULL, 
	created_by UUID, 
	published_at TIMESTAMP WITH TIME ZONE, 
	is_active BOOLEAN DEFAULT 'false' NOT NULL, 
	created_at TIMESTAMP WITH TIME ZONE DEFAULT now() NOT NULL, 
	updated_at TIMESTAMP WITH TIME ZONE DEFAULT now() NOT NULL, 
	CONSTRAINT pk_domain_profile PRIMARY KEY (id), 
	CONSTRAINT uq_domain_profile_tenant_id_version UNIQUE (tenant_id, version), 
	CONSTRAINT fk_domain_profile_tenant_id_tenant FOREIGN KEY(tenant_id) REFERENCES tenant (id) ON DELETE CASCADE, 
	CONSTRAINT fk_domain_profile_created_by_user FOREIGN KEY(created_by) REFERENCES "user" (id) ON DELETE SET NULL
);

CREATE INDEX ix_domain_profile_active ON domain_profile (tenant_id) WHERE is_active;

CREATE TABLE eval_case (
	id UUID DEFAULT gen_random_uuid() NOT NULL, 
	tenant_id UUID NOT NULL, 
	name VARCHAR(255) NOT NULL, 
	input TEXT NOT NULL, 
	input_history JSONB DEFAULT '[]' NOT NULL, 
	locale VARCHAR(8) DEFAULT 'en' NOT NULL, 
	chips VARCHAR(128)[] DEFAULT '{}' NOT NULL, 
	location JSONB, 
	expect JSONB NOT NULL, 
	category VARCHAR(64) DEFAULT 'general' NOT NULL, 
	is_safety BOOLEAN DEFAULT 'false' NOT NULL, 
	is_active BOOLEAN DEFAULT 'true' NOT NULL, 
	source VARCHAR(16) DEFAULT 'manual' NOT NULL, 
	source_ref VARCHAR(255), 
	created_by UUID, 
	created_at TIMESTAMP WITH TIME ZONE DEFAULT now() NOT NULL, 
	updated_at TIMESTAMP WITH TIME ZONE DEFAULT now() NOT NULL, 
	CONSTRAINT pk_eval_case PRIMARY KEY (id), 
	CONSTRAINT ck_eval_case_source_valid CHECK (source IN ('manual','mined','feedback','generated')), 
	CONSTRAINT fk_eval_case_tenant_id_tenant FOREIGN KEY(tenant_id) REFERENCES tenant (id) ON DELETE CASCADE, 
	CONSTRAINT fk_eval_case_created_by_user FOREIGN KEY(created_by) REFERENCES "user" (id) ON DELETE SET NULL
);

CREATE INDEX ix_eval_case_safety ON eval_case (tenant_id, category) WHERE is_safety AND is_active;

CREATE INDEX ix_eval_case_tenant ON eval_case (tenant_id) WHERE is_active;

CREATE TABLE eval_run (
	id UUID DEFAULT gen_random_uuid() NOT NULL, 
	tenant_id UUID NOT NULL, 
	suite VARCHAR(32) NOT NULL, 
	provider VARCHAR(16) NOT NULL, 
	model VARCHAR(128) NOT NULL, 
	case_count INTEGER DEFAULT '0' NOT NULL, 
	passed_count INTEGER DEFAULT '0' NOT NULL, 
	failed_count INTEGER DEFAULT '0' NOT NULL, 
	score_avg NUMERIC(5, 4), 
	total_tokens INTEGER DEFAULT '0' NOT NULL, 
	total_cost_usd NUMERIC(12, 6) DEFAULT '0' NOT NULL, 
	duration_ms INTEGER, 
	commit_sha VARCHAR(64), 
	status VARCHAR(16) DEFAULT 'running' NOT NULL, 
	detail JSONB DEFAULT '{}' NOT NULL, 
	started_at TIMESTAMP WITH TIME ZONE DEFAULT now() NOT NULL, 
	finished_at TIMESTAMP WITH TIME ZONE, 
	CONSTRAINT pk_eval_run PRIMARY KEY (id), 
	CONSTRAINT ck_eval_run_status_valid CHECK (status IN ('running','completed','failed','aborted')), 
	CONSTRAINT fk_eval_run_tenant_id_tenant FOREIGN KEY(tenant_id) REFERENCES tenant (id) ON DELETE CASCADE
);

CREATE INDEX ix_eval_run_tenant ON eval_run (tenant_id, started_at);

CREATE TABLE ingestion_job (
	id UUID DEFAULT gen_random_uuid() NOT NULL, 
	tenant_id UUID NOT NULL, 
	vertical_pack_slug VARCHAR(64), 
	source_type VARCHAR(16) NOT NULL, 
	source_ref TEXT, 
	status VARCHAR(24) DEFAULT 'queued' NOT NULL, 
	total_rows INTEGER DEFAULT '0' NOT NULL, 
	processed_rows INTEGER DEFAULT '0' NOT NULL, 
	created_rows INTEGER DEFAULT '0' NOT NULL, 
	updated_rows INTEGER DEFAULT '0' NOT NULL, 
	rejected_rows INTEGER DEFAULT '0' NOT NULL, 
	column_mapping JSONB DEFAULT '{}' NOT NULL, 
	tag_suggestions JSONB DEFAULT '{}' NOT NULL, 
	stats JSONB DEFAULT '{}' NOT NULL, 
	error TEXT, 
	created_by UUID, 
	created_at TIMESTAMP WITH TIME ZONE DEFAULT now() NOT NULL, 
	started_at TIMESTAMP WITH TIME ZONE, 
	finished_at TIMESTAMP WITH TIME ZONE, 
	CONSTRAINT pk_ingestion_job PRIMARY KEY (id), 
	CONSTRAINT ck_ingestion_job_source_type_valid CHECK (source_type IN ('csv','sheet','api','manual','pdf','html')), 
	CONSTRAINT ck_ingestion_job_status_valid CHECK (status IN ('queued','running','awaiting_review','completed','failed','cancelled')), 
	CONSTRAINT fk_ingestion_job_tenant_id_tenant FOREIGN KEY(tenant_id) REFERENCES tenant (id) ON DELETE CASCADE, 
	CONSTRAINT fk_ingestion_job_vertical_pack_slug_vertical_pack FOREIGN KEY(vertical_pack_slug) REFERENCES vertical_pack (slug), 
	CONSTRAINT fk_ingestion_job_created_by_user FOREIGN KEY(created_by) REFERENCES "user" (id) ON DELETE SET NULL
);

CREATE INDEX ix_ingestion_job_tenant ON ingestion_job (tenant_id, created_at);

CREATE TABLE knowledge_document (
	id UUID DEFAULT gen_random_uuid() NOT NULL, 
	tenant_id UUID NOT NULL, 
	title VARCHAR(512) NOT NULL, 
	source_type VARCHAR(16) DEFAULT 'manual' NOT NULL, 
	source_ref TEXT, 
	language VARCHAR(8) DEFAULT 'en' NOT NULL, 
	raw_text TEXT, 
	checksum VARCHAR(64), 
	status VARCHAR(16) DEFAULT 'active' NOT NULL, 
	created_at TIMESTAMP WITH TIME ZONE DEFAULT now() NOT NULL, 
	updated_at TIMESTAMP WITH TIME ZONE DEFAULT now() NOT NULL, 
	CONSTRAINT pk_knowledge_document PRIMARY KEY (id), 
	CONSTRAINT ck_knowledge_document_source_type_valid CHECK (source_type IN ('manual','url','pdf','html','csv','menu')), 
	CONSTRAINT ck_knowledge_document_status_valid CHECK (status IN ('active','archived')), 
	CONSTRAINT fk_knowledge_document_tenant_id_tenant FOREIGN KEY(tenant_id) REFERENCES tenant (id) ON DELETE CASCADE
);

CREATE INDEX ix_knowledge_document_tenant ON knowledge_document (tenant_id, status);

CREATE TABLE membership (
	id UUID DEFAULT gen_random_uuid() NOT NULL, 
	user_id UUID NOT NULL, 
	tenant_id UUID NOT NULL, 
	role VARCHAR(16) NOT NULL, 
	created_at TIMESTAMP WITH TIME ZONE DEFAULT now() NOT NULL, 
	updated_at TIMESTAMP WITH TIME ZONE DEFAULT now() NOT NULL, 
	CONSTRAINT pk_membership PRIMARY KEY (id), 
	CONSTRAINT ck_membership_role_valid CHECK (role IN ('owner','staff','viewer')), 
	CONSTRAINT fk_membership_user_id_user FOREIGN KEY(user_id) REFERENCES "user" (id) ON DELETE CASCADE, 
	CONSTRAINT fk_membership_tenant_id_tenant FOREIGN KEY(tenant_id) REFERENCES tenant (id) ON DELETE CASCADE
);

CREATE INDEX ix_membership_tenant ON membership (tenant_id);

CREATE UNIQUE INDEX uq_membership_user_tenant ON membership (user_id, tenant_id);

CREATE TABLE prompt_version (
	id UUID DEFAULT gen_random_uuid() NOT NULL, 
	tenant_id UUID, 
	vertical_pack_slug VARCHAR(64), 
	version INTEGER NOT NULL, 
	component VARCHAR(16) NOT NULL, 
	content TEXT NOT NULL, 
	content_hash VARCHAR(64) NOT NULL, 
	notes TEXT, 
	created_by UUID, 
	created_at TIMESTAMP WITH TIME ZONE DEFAULT now() NOT NULL, 
	is_active BOOLEAN DEFAULT 'false' NOT NULL, 
	CONSTRAINT pk_prompt_version PRIMARY KEY (id), 
	CONSTRAINT ck_prompt_version_component_valid CHECK (component IN ('core','pack','tenant')), 
	CONSTRAINT fk_prompt_version_tenant_id_tenant FOREIGN KEY(tenant_id) REFERENCES tenant (id) ON DELETE CASCADE, 
	CONSTRAINT fk_prompt_version_vertical_pack_slug_vertical_pack FOREIGN KEY(vertical_pack_slug) REFERENCES vertical_pack (slug), 
	CONSTRAINT fk_prompt_version_created_by_user FOREIGN KEY(created_by) REFERENCES "user" (id) ON DELETE SET NULL
);

CREATE INDEX ix_prompt_version_active ON prompt_version (tenant_id, component) WHERE is_active;

CREATE TABLE refresh_token (
	id UUID DEFAULT gen_random_uuid() NOT NULL, 
	user_id UUID NOT NULL, 
	tenant_id UUID, 
	token_hash VARCHAR(64) NOT NULL, 
	family_id UUID NOT NULL, 
	user_agent TEXT, 
	ip_hash VARCHAR(64), 
	expires_at TIMESTAMP WITH TIME ZONE NOT NULL, 
	revoked_at TIMESTAMP WITH TIME ZONE, 
	created_at TIMESTAMP WITH TIME ZONE DEFAULT now() NOT NULL, 
	CONSTRAINT pk_refresh_token PRIMARY KEY (id), 
	CONSTRAINT uq_refresh_token_token_hash UNIQUE (token_hash), 
	CONSTRAINT fk_refresh_token_user_id_user FOREIGN KEY(user_id) REFERENCES "user" (id) ON DELETE CASCADE, 
	CONSTRAINT fk_refresh_token_tenant_id_tenant FOREIGN KEY(tenant_id) REFERENCES tenant (id) ON DELETE CASCADE
);

CREATE INDEX ix_refresh_token_family ON refresh_token (family_id);

CREATE INDEX ix_refresh_token_user_id ON refresh_token (user_id);

CREATE TABLE tag (
	id UUID DEFAULT gen_random_uuid() NOT NULL, 
	tenant_id UUID NOT NULL, 
	name VARCHAR(128) NOT NULL, 
	slug VARCHAR(128) NOT NULL, 
	entity_type VARCHAR(64), 
	synonyms VARCHAR(128)[] DEFAULT '{}' NOT NULL, 
	created_at TIMESTAMP WITH TIME ZONE DEFAULT now() NOT NULL, 
	CONSTRAINT pk_tag PRIMARY KEY (id), 
	CONSTRAINT uq_tag_tenant_id_slug UNIQUE (tenant_id, slug), 
	CONSTRAINT fk_tag_tenant_id_tenant FOREIGN KEY(tenant_id) REFERENCES tenant (id) ON DELETE CASCADE
);

CREATE INDEX ix_tag_tenant_entity ON tag (tenant_id, entity_type);

CREATE TABLE tenant_domain (
	id UUID DEFAULT gen_random_uuid() NOT NULL, 
	tenant_id UUID NOT NULL, 
	origin TEXT NOT NULL, 
	is_widget_origin BOOLEAN DEFAULT 'true' NOT NULL, 
	is_admin_origin BOOLEAN DEFAULT 'false' NOT NULL, 
	allow_wildcard BOOLEAN DEFAULT 'false' NOT NULL, 
	created_at TIMESTAMP WITH TIME ZONE DEFAULT now() NOT NULL, 
	CONSTRAINT pk_tenant_domain PRIMARY KEY (id), 
	CONSTRAINT uq_tenant_domain_tenant_id_origin UNIQUE (tenant_id, origin), 
	CONSTRAINT fk_tenant_domain_tenant_id_tenant FOREIGN KEY(tenant_id) REFERENCES tenant (id) ON DELETE CASCADE
);

CREATE INDEX ix_tenant_domain_tenant_id ON tenant_domain (tenant_id);

CREATE TABLE vector_index_state (
	tenant_id UUID NOT NULL, 
	index_name VARCHAR(128) NOT NULL, 
	namespace VARCHAR(255) NOT NULL, 
	embed_model VARCHAR(128) NOT NULL, 
	dimension INTEGER NOT NULL, 
	rerank_model VARCHAR(128), 
	generation INTEGER DEFAULT '1' NOT NULL, 
	vector_count INTEGER DEFAULT '0' NOT NULL, 
	item_count INTEGER DEFAULT '0' NOT NULL, 
	chunk_count INTEGER DEFAULT '0' NOT NULL, 
	last_full_sync_at TIMESTAMP WITH TIME ZONE, 
	last_incremental_at TIMESTAMP WITH TIME ZONE, 
	state VARCHAR(16) DEFAULT 'pending' NOT NULL, 
	updated_at TIMESTAMP WITH TIME ZONE DEFAULT now() NOT NULL, 
	CONSTRAINT pk_vector_index_state PRIMARY KEY (tenant_id), 
	CONSTRAINT ck_vector_index_state_state_valid CHECK (state IN ('pending','building','ready','stale','error')), 
	CONSTRAINT fk_vector_index_state_tenant_id_tenant FOREIGN KEY(tenant_id) REFERENCES tenant (id) ON DELETE CASCADE
);

CREATE TABLE catalog_item_tag (
	tenant_id UUID NOT NULL, 
	item_id UUID NOT NULL, 
	tag_id UUID NOT NULL, 
	CONSTRAINT pk_catalog_item_tag PRIMARY KEY (tenant_id, item_id, tag_id), 
	CONSTRAINT fk_catalog_item_tag_tenant_id_tenant FOREIGN KEY(tenant_id) REFERENCES tenant (id) ON DELETE CASCADE, 
	CONSTRAINT fk_catalog_item_tag_item_id_catalog_item FOREIGN KEY(item_id) REFERENCES catalog_item (id) ON DELETE CASCADE, 
	CONSTRAINT fk_catalog_item_tag_tag_id_tag FOREIGN KEY(tag_id) REFERENCES tag (id) ON DELETE CASCADE
);

CREATE INDEX ix_catalog_item_tag_tag ON catalog_item_tag (tenant_id, tag_id);

CREATE TABLE ingestion_row (
	id UUID DEFAULT gen_random_uuid() NOT NULL, 
	tenant_id UUID NOT NULL, 
	job_id UUID NOT NULL, 
	ordinal INTEGER NOT NULL, 
	raw JSONB DEFAULT '{}' NOT NULL, 
	normalized JSONB, 
	decision VARCHAR(16) DEFAULT 'pending' NOT NULL, 
	item_id UUID, 
	errors TEXT[] DEFAULT '{}' NOT NULL, 
	warnings TEXT[] DEFAULT '{}' NOT NULL, 
	created_at TIMESTAMP WITH TIME ZONE DEFAULT now() NOT NULL, 
	CONSTRAINT pk_ingestion_row PRIMARY KEY (id), 
	CONSTRAINT ck_ingestion_row_decision_valid CHECK (decision IN ('pending','create','update','skip','invalid')), 
	CONSTRAINT uq_ingestion_row_job_id_ordinal UNIQUE (job_id, ordinal), 
	CONSTRAINT fk_ingestion_row_tenant_id_tenant FOREIGN KEY(tenant_id) REFERENCES tenant (id) ON DELETE CASCADE, 
	CONSTRAINT fk_ingestion_row_job_id_ingestion_job FOREIGN KEY(job_id) REFERENCES ingestion_job (id) ON DELETE CASCADE, 
	CONSTRAINT fk_ingestion_row_item_id_catalog_item FOREIGN KEY(item_id) REFERENCES catalog_item (id) ON DELETE SET NULL
);

CREATE INDEX ix_ingestion_row_job_decision ON ingestion_row (job_id, decision);

CREATE TABLE knowledge_chunk (
	id UUID DEFAULT gen_random_uuid() NOT NULL, 
	tenant_id UUID NOT NULL, 
	document_id UUID NOT NULL, 
	ordinal INTEGER NOT NULL, 
	content TEXT NOT NULL, 
	token_count INTEGER, 
	char_start INTEGER, 
	char_end INTEGER, 
	embedding_state VARCHAR(16) DEFAULT 'pending' NOT NULL, 
	embedding_version INTEGER, 
	created_at TIMESTAMP WITH TIME ZONE DEFAULT now() NOT NULL, 
	CONSTRAINT pk_knowledge_chunk PRIMARY KEY (id), 
	CONSTRAINT ck_knowledge_chunk_embedding_state_valid CHECK (embedding_state IN ('pending','indexed','stale','failed')), 
	CONSTRAINT uq_knowledge_chunk_document_id_ordinal UNIQUE (document_id, ordinal), 
	CONSTRAINT fk_knowledge_chunk_tenant_id_tenant FOREIGN KEY(tenant_id) REFERENCES tenant (id) ON DELETE CASCADE, 
	CONSTRAINT fk_knowledge_chunk_document_id_knowledge_document FOREIGN KEY(document_id) REFERENCES knowledge_document (id) ON DELETE CASCADE
);

CREATE INDEX ix_knowledge_chunk_embed ON knowledge_chunk (tenant_id, embedding_state);

CREATE TABLE message (
	id UUID DEFAULT gen_random_uuid() NOT NULL, 
	tenant_id UUID NOT NULL, 
	conversation_id UUID NOT NULL, 
	role VARCHAR(16) NOT NULL, 
	content TEXT NOT NULL, 
	content_hash VARCHAR(64), 
	is_redacted BOOLEAN DEFAULT 'false' NOT NULL, 
	meta JSONB DEFAULT '{}' NOT NULL, 
	trace_id UUID, 
	seq INTEGER NOT NULL, 
	created_at TIMESTAMP WITH TIME ZONE DEFAULT now() NOT NULL, 
	CONSTRAINT pk_message PRIMARY KEY (id), 
	CONSTRAINT ck_message_role_valid CHECK (role IN ('user','assistant','system','tool')), 
	CONSTRAINT uq_message_conversation_id_seq UNIQUE (conversation_id, seq), 
	CONSTRAINT fk_message_tenant_id_tenant FOREIGN KEY(tenant_id) REFERENCES tenant (id) ON DELETE CASCADE, 
	CONSTRAINT fk_message_conversation_id_conversation FOREIGN KEY(conversation_id) REFERENCES conversation (id) ON DELETE CASCADE
);

CREATE INDEX ix_message_tenant_created ON message (tenant_id, created_at);

CREATE INDEX ix_message_trace ON message (trace_id) WHERE trace_id IS NOT NULL;

CREATE TABLE trace (
	id UUID DEFAULT gen_random_uuid() NOT NULL, 
	tenant_id UUID NOT NULL, 
	conversation_id UUID, 
	session_id VARCHAR(128) NOT NULL, 
	channel VARCHAR(16) DEFAULT 'widget' NOT NULL, 
	turn_index INTEGER DEFAULT '1' NOT NULL, 
	locale VARCHAR(8), 
	user_message TEXT, 
	understanding JSONB, 
	response_payload JSONB, 
	provider VARCHAR(16) NOT NULL, 
	models JSONB DEFAULT '{}' NOT NULL, 
	prompt_version_ids UUID[] DEFAULT '{}' NOT NULL, 
	pack_version INTEGER, 
	steps INTEGER DEFAULT '0' NOT NULL, 
	status VARCHAR(24) DEFAULT 'completed' NOT NULL, 
	error_code VARCHAR(64), 
	error_message TEXT, 
	latency_ms_total INTEGER, 
	latency_ms_first_token INTEGER, 
	ttfb_ms INTEGER, 
	tool_calls_count INTEGER DEFAULT '0' NOT NULL, 
	input_tokens INTEGER DEFAULT '0' NOT NULL, 
	output_tokens INTEGER DEFAULT '0' NOT NULL, 
	cached_tokens INTEGER DEFAULT '0' NOT NULL, 
	cost_usd NUMERIC(12, 6) DEFAULT '0' NOT NULL, 
	zero_result BOOLEAN DEFAULT 'false' NOT NULL, 
	cache_hit BOOLEAN DEFAULT 'false' NOT NULL, 
	truncated BOOLEAN DEFAULT 'false' NOT NULL, 
	langfuse_trace_id VARCHAR(64), 
	created_at TIMESTAMP WITH TIME ZONE DEFAULT now() NOT NULL, 
	CONSTRAINT pk_trace PRIMARY KEY (id), 
	CONSTRAINT ck_trace_status_valid CHECK (status IN ('completed','failed','budget_exceeded','aborted','cached')), 
	CONSTRAINT fk_trace_tenant_id_tenant FOREIGN KEY(tenant_id) REFERENCES tenant (id) ON DELETE CASCADE, 
	CONSTRAINT fk_trace_conversation_id_conversation FOREIGN KEY(conversation_id) REFERENCES conversation (id) ON DELETE CASCADE
);

CREATE INDEX ix_trace_conversation ON trace (conversation_id, created_at);

CREATE INDEX ix_trace_failed ON trace (tenant_id, created_at) WHERE status IN ('failed','budget_exceeded','aborted');

CREATE INDEX ix_trace_langfuse ON trace (langfuse_trace_id) WHERE langfuse_trace_id IS NOT NULL;

CREATE INDEX ix_trace_tenant_created ON trace (tenant_id, created_at);

CREATE INDEX ix_trace_tenant_status ON trace (tenant_id, status, created_at);

CREATE INDEX ix_trace_zero_result ON trace (tenant_id, created_at) WHERE zero_result;

CREATE TABLE content_gap (
	id UUID DEFAULT gen_random_uuid() NOT NULL, 
	tenant_id UUID NOT NULL, 
	trace_id UUID, 
	conversation_id UUID, 
	normalized_query TEXT NOT NULL, 
	query_hash VARCHAR(64) NOT NULL, 
	intent VARCHAR(64), 
	constraints JSONB DEFAULT '{}' NOT NULL, 
	relaxed_constraints VARCHAR(64)[] DEFAULT '{}' NOT NULL, 
	asked_question BOOLEAN DEFAULT 'false' NOT NULL, 
	occurrences INTEGER DEFAULT '1' NOT NULL, 
	last_seen_at TIMESTAMP WITH TIME ZONE DEFAULT now() NOT NULL, 
	created_at TIMESTAMP WITH TIME ZONE DEFAULT now() NOT NULL, 
	CONSTRAINT pk_content_gap PRIMARY KEY (id), 
	CONSTRAINT uq_content_gap_tenant_id_query_hash UNIQUE (tenant_id, query_hash), 
	CONSTRAINT fk_content_gap_tenant_id_tenant FOREIGN KEY(tenant_id) REFERENCES tenant (id) ON DELETE CASCADE, 
	CONSTRAINT fk_content_gap_trace_id_trace FOREIGN KEY(trace_id) REFERENCES trace (id) ON DELETE SET NULL, 
	CONSTRAINT fk_content_gap_conversation_id_conversation FOREIGN KEY(conversation_id) REFERENCES conversation (id) ON DELETE SET NULL
);

CREATE INDEX ix_content_gap_count ON content_gap (tenant_id, occurrences);

CREATE INDEX ix_content_gap_tenant_last ON content_gap (tenant_id, last_seen_at);

CREATE TABLE eval_result (
	id UUID DEFAULT gen_random_uuid() NOT NULL, 
	tenant_id UUID NOT NULL, 
	eval_run_id UUID NOT NULL, 
	eval_case_id UUID NOT NULL, 
	passed BOOLEAN NOT NULL, 
	score NUMERIC(5, 4), 
	judge_model VARCHAR(128), 
	judge_reason TEXT, 
	response JSONB, 
	trace_id UUID, 
	latency_ms INTEGER, 
	cost_usd NUMERIC(12, 6) DEFAULT '0' NOT NULL, 
	created_at TIMESTAMP WITH TIME ZONE DEFAULT now() NOT NULL, 
	CONSTRAINT pk_eval_result PRIMARY KEY (id), 
	CONSTRAINT uq_eval_result_eval_run_id_eval_case_id UNIQUE (eval_run_id, eval_case_id), 
	CONSTRAINT fk_eval_result_tenant_id_tenant FOREIGN KEY(tenant_id) REFERENCES tenant (id) ON DELETE CASCADE, 
	CONSTRAINT fk_eval_result_eval_run_id_eval_run FOREIGN KEY(eval_run_id) REFERENCES eval_run (id) ON DELETE CASCADE, 
	CONSTRAINT fk_eval_result_eval_case_id_eval_case FOREIGN KEY(eval_case_id) REFERENCES eval_case (id) ON DELETE CASCADE, 
	CONSTRAINT fk_eval_result_trace_id_trace FOREIGN KEY(trace_id) REFERENCES trace (id) ON DELETE SET NULL
);

CREATE INDEX ix_eval_result_case ON eval_result (tenant_id, eval_case_id, created_at);

CREATE INDEX ix_eval_result_failed ON eval_result (eval_run_id) WHERE NOT passed;

CREATE TABLE feedback (
	id UUID DEFAULT gen_random_uuid() NOT NULL, 
	tenant_id UUID NOT NULL, 
	conversation_id UUID, 
	trace_id UUID, 
	message_id UUID, 
	rating SMALLINT, 
	tags VARCHAR(64)[] DEFAULT '{}' NOT NULL, 
	comment TEXT, 
	trigger VARCHAR(16) DEFAULT 'idle' NOT NULL, 
	review_status VARCHAR(24) DEFAULT 'none' NOT NULL, 
	promoted_eval_case_id UUID, 
	reviewed_by UUID, 
	reviewed_at TIMESTAMP WITH TIME ZONE, 
	review_note TEXT, 
	created_at TIMESTAMP WITH TIME ZONE DEFAULT now() NOT NULL, 
	CONSTRAINT pk_feedback PRIMARY KEY (id), 
	CONSTRAINT ck_feedback_rating_valid CHECK (rating IS NULL OR (rating >= 1 AND rating <= 5)), 
	CONSTRAINT ck_feedback_trigger_valid CHECK (trigger IN ('idle','action_click','thanks','widget_close','manual','handoff')), 
	CONSTRAINT ck_feedback_review_status_valid CHECK (review_status IN ('none','queued','in_review','resolved','promoted_to_eval','discarded')), 
	CONSTRAINT fk_feedback_tenant_id_tenant FOREIGN KEY(tenant_id) REFERENCES tenant (id) ON DELETE CASCADE, 
	CONSTRAINT fk_feedback_conversation_id_conversation FOREIGN KEY(conversation_id) REFERENCES conversation (id) ON DELETE SET NULL, 
	CONSTRAINT fk_feedback_trace_id_trace FOREIGN KEY(trace_id) REFERENCES trace (id) ON DELETE SET NULL, 
	CONSTRAINT fk_feedback_message_id_message FOREIGN KEY(message_id) REFERENCES message (id) ON DELETE SET NULL, 
	CONSTRAINT fk_feedback_reviewed_by_user FOREIGN KEY(reviewed_by) REFERENCES "user" (id) ON DELETE SET NULL
);

CREATE INDEX ix_feedback_low_rating ON feedback (tenant_id, created_at) WHERE rating <= 2;

CREATE INDEX ix_feedback_review_queue ON feedback (tenant_id, created_at) WHERE review_status = 'queued';

CREATE INDEX ix_feedback_tenant_created ON feedback (tenant_id, created_at);

CREATE TABLE lead (
	id UUID DEFAULT gen_random_uuid() NOT NULL, 
	tenant_id UUID NOT NULL, 
	conversation_id UUID, 
	trace_id UUID, 
	lead_type VARCHAR(64) NOT NULL, 
	payload JSONB DEFAULT '{}' NOT NULL, 
	status VARCHAR(16) DEFAULT 'new' NOT NULL, 
	contact_name VARCHAR(255), 
	contact_phone VARCHAR(32), 
	contact_email VARCHAR(320), 
	notes TEXT, 
	forwarded_to VARCHAR(255), 
	forwarded_at TIMESTAMP WITH TIME ZONE, 
	created_at TIMESTAMP WITH TIME ZONE DEFAULT now() NOT NULL, 
	updated_at TIMESTAMP WITH TIME ZONE DEFAULT now() NOT NULL, 
	CONSTRAINT pk_lead PRIMARY KEY (id), 
	CONSTRAINT ck_lead_status_valid CHECK (status IN ('new','contacted','qualified','won','lost','spam')), 
	CONSTRAINT fk_lead_tenant_id_tenant FOREIGN KEY(tenant_id) REFERENCES tenant (id) ON DELETE CASCADE, 
	CONSTRAINT fk_lead_conversation_id_conversation FOREIGN KEY(conversation_id) REFERENCES conversation (id) ON DELETE SET NULL, 
	CONSTRAINT fk_lead_trace_id_trace FOREIGN KEY(trace_id) REFERENCES trace (id) ON DELETE SET NULL
);

CREATE INDEX ix_lead_tenant_status ON lead (tenant_id, status, created_at);

CREATE INDEX ix_lead_unforwarded ON lead (tenant_id, created_at) WHERE forwarded_at IS NULL;

CREATE TABLE tool_call (
	id UUID DEFAULT gen_random_uuid() NOT NULL, 
	tenant_id UUID NOT NULL, 
	trace_id UUID NOT NULL, 
	step INTEGER NOT NULL, 
	tool_name VARCHAR(64) NOT NULL, 
	arguments JSONB DEFAULT '{}' NOT NULL, 
	result_count INTEGER, 
	result_ids UUID[] DEFAULT '{}' NOT NULL, 
	ok BOOLEAN DEFAULT 'true' NOT NULL, 
	error_code VARCHAR(64), 
	latency_ms INTEGER, 
	tokens INTEGER DEFAULT '0' NOT NULL, 
	cost_usd NUMERIC(12, 6) DEFAULT '0' NOT NULL, 
	created_at TIMESTAMP WITH TIME ZONE DEFAULT now() NOT NULL, 
	CONSTRAINT pk_tool_call PRIMARY KEY (id), 
	CONSTRAINT fk_tool_call_tenant_id_tenant FOREIGN KEY(tenant_id) REFERENCES tenant (id) ON DELETE CASCADE, 
	CONSTRAINT fk_tool_call_trace_id_trace FOREIGN KEY(trace_id) REFERENCES trace (id) ON DELETE CASCADE
);

CREATE INDEX ix_tool_call_failure ON tool_call (tenant_id, created_at) WHERE NOT ok;

CREATE INDEX ix_tool_call_name ON tool_call (tenant_id, tool_name, created_at);

CREATE INDEX ix_tool_call_trace ON tool_call (trace_id, step);

CREATE TABLE usage_record (
	id UUID DEFAULT gen_random_uuid() NOT NULL, 
	tenant_id UUID NOT NULL, 
	trace_id UUID, 
	conversation_id UUID, 
	provider VARCHAR(16) NOT NULL, 
	model VARCHAR(128) NOT NULL, 
	purpose VARCHAR(16) NOT NULL, 
	input_tokens INTEGER DEFAULT '0' NOT NULL, 
	output_tokens INTEGER DEFAULT '0' NOT NULL, 
	cached_tokens INTEGER DEFAULT '0' NOT NULL, 
	cost_usd NUMERIC(12, 6) DEFAULT '0' NOT NULL, 
	latency_ms INTEGER, 
	created_at TIMESTAMP WITH TIME ZONE DEFAULT now() NOT NULL, 
	CONSTRAINT pk_usage_record PRIMARY KEY (id), 
	CONSTRAINT ck_usage_record_purpose_valid CHECK (purpose IN ('understand','compose','summarize','judge','map','embed','rerank')), 
	CONSTRAINT fk_usage_record_tenant_id_tenant FOREIGN KEY(tenant_id) REFERENCES tenant (id) ON DELETE CASCADE, 
	CONSTRAINT fk_usage_record_trace_id_trace FOREIGN KEY(trace_id) REFERENCES trace (id) ON DELETE CASCADE, 
	CONSTRAINT fk_usage_record_conversation_id_conversation FOREIGN KEY(conversation_id) REFERENCES conversation (id) ON DELETE SET NULL
);

CREATE INDEX ix_usage_tenant_created ON usage_record (tenant_id, created_at);

CREATE INDEX ix_usage_tenant_day ON usage_record (tenant_id, created_at) INCLUDE (input_tokens, output_tokens, cost_usd);

CREATE INDEX ix_usage_tenant_model ON usage_record (tenant_id, model, created_at);

CREATE TABLE lead_event (
	id UUID DEFAULT gen_random_uuid() NOT NULL, 
	tenant_id UUID NOT NULL, 
	lead_id UUID, 
	conversation_id UUID, 
	trace_id UUID, 
	message_id UUID, 
	event_type VARCHAR(32) NOT NULL, 
	target_kind VARCHAR(16), 
	target_id UUID, 
	source VARCHAR(16) DEFAULT 'widget' NOT NULL, 
	meta JSONB DEFAULT '{}' NOT NULL, 
	created_at TIMESTAMP WITH TIME ZONE DEFAULT now() NOT NULL, 
	CONSTRAINT pk_lead_event PRIMARY KEY (id), 
	CONSTRAINT ck_lead_event_event_type_valid CHECK (event_type IN ('whatsapp_click','call_click','enquiry_submit','rfq_submit','appointment_submit','handoff_request','item_view','result_click')), 
	CONSTRAINT ck_lead_event_target_kind_valid CHECK (target_kind IN ('tenant','item')), 
	CONSTRAINT fk_lead_event_tenant_id_tenant FOREIGN KEY(tenant_id) REFERENCES tenant (id) ON DELETE CASCADE, 
	CONSTRAINT fk_lead_event_lead_id_lead FOREIGN KEY(lead_id) REFERENCES lead (id) ON DELETE CASCADE, 
	CONSTRAINT fk_lead_event_conversation_id_conversation FOREIGN KEY(conversation_id) REFERENCES conversation (id) ON DELETE SET NULL, 
	CONSTRAINT fk_lead_event_trace_id_trace FOREIGN KEY(trace_id) REFERENCES trace (id) ON DELETE SET NULL, 
	CONSTRAINT fk_lead_event_message_id_message FOREIGN KEY(message_id) REFERENCES message (id) ON DELETE SET NULL
);

CREATE INDEX ix_lead_event_conversation ON lead_event (conversation_id);

CREATE INDEX ix_lead_event_tenant_created ON lead_event (tenant_id, created_at);
