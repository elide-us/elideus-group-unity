SET ANSI_NULLS ON;
GO
SET QUOTED_IDENTIFIER ON;
GO

IF SCHEMA_ID(N'etg') IS NULL EXEC(N'CREATE SCHEMA [etg]');
GO

-- =====================================================================
-- Static prelude: types table
-- =====================================================================
CREATE TABLE [etg].[primitives_types] (
  [key_guid] UNIQUEIDENTIFIER NOT NULL,
  [ref_package_guid] UNIQUEIDENTIFIER NULL,
  [pub_name] NVARCHAR(64) NOT NULL,
  [pub_mssql_sys_type] NVARCHAR(64) NULL,
  [pub_odbc_type_code] SMALLINT NOT NULL,
  [pub_default_length] INT NULL,
  [pub_emits_length] BIT DEFAULT (0) NOT NULL,
  [pub_mssql_type] NVARCHAR(128) NOT NULL,
  [pub_postgresql_type] NVARCHAR(128) NULL,
  [pub_mysql_type] NVARCHAR(128) NULL,
  [pub_python_type] NVARCHAR(64) NOT NULL,
  [pub_typescript_type] NVARCHAR(64) NOT NULL,
  [pub_json_type] NVARCHAR(64) NOT NULL,
  [pub_rust_type] NVARCHAR(64) NOT NULL,
  [pub_lua_type] NVARCHAR(64) NOT NULL,
  [pub_c_type] NVARCHAR(64) NOT NULL,
  [pub_cpp_stl_type] NVARCHAR(64) NOT NULL,
  [pub_cpp_win32_type] NVARCHAR(64) NOT NULL,
  [pub_notes] NVARCHAR(512) NULL,
  [priv_created_on] DATETIMEOFFSET(7) DEFAULT (SYSDATETIMEOFFSET()) NOT NULL,
  [priv_modified_on] DATETIMEOFFSET(7) DEFAULT (SYSDATETIMEOFFSET()) NOT NULL
);
ALTER TABLE [etg].[primitives_types] ADD CONSTRAINT [PK_primitives_types] PRIMARY KEY CLUSTERED ([key_guid]);
ALTER TABLE [etg].[primitives_types] ADD CONSTRAINT [UQ_pt_name] UNIQUE NONCLUSTERED ([pub_name]);
GO

-- =====================================================================
-- Generative section
-- =====================================================================
-- Tables
CREATE TABLE [dbo].[service_audit_tables] (
  [key_guid] UNIQUEIDENTIFIER NOT NULL,
  [ref_package_guid] UNIQUEIDENTIFIER NULL,
  [ref_table_guid] UNIQUEIDENTIFIER NOT NULL,
  [pub_log_insert] BIT DEFAULT (0) NOT NULL,
  [pub_log_read] BIT DEFAULT (0) NOT NULL,
  [pub_log_update] BIT DEFAULT (0) NOT NULL,
  [pub_log_delete] BIT DEFAULT (0) NOT NULL,
  [pub_notes] NVARCHAR(512) NULL,
  [priv_created_on] DATETIMEOFFSET(7) DEFAULT (SYSDATETIMEOFFSET()) NOT NULL,
  [priv_modified_on] DATETIMEOFFSET(7) DEFAULT (SYSDATETIMEOFFSET()) NOT NULL
);
CREATE TABLE [dbo].[service_hosts] (
  [key_guid] UNIQUEIDENTIFIER NOT NULL,
  [ref_package_guid] UNIQUEIDENTIFIER NULL,
  [ref_status_enum_guid] UNIQUEIDENTIFIER NOT NULL,
  [ref_entrypoint_guid] UNIQUEIDENTIFIER NULL,
  [pub_host_name] NVARCHAR(256) NOT NULL,
  [pub_pid] INT NOT NULL,
  [pub_kernel_version] NVARCHAR(64) NOT NULL,
  [pub_core_version] NVARCHAR(64) NULL,
  [pub_connections] INT DEFAULT (0) NOT NULL,
  [pub_started_on] DATETIMEOFFSET(7) DEFAULT (SYSDATETIMEOFFSET()) NOT NULL,
  [pub_heartbeat_on] DATETIMEOFFSET(7) DEFAULT (SYSDATETIMEOFFSET()) NOT NULL,
  [pub_lease_until] DATETIMEOFFSET(7) NULL,
  [priv_created_on] DATETIMEOFFSET(7) DEFAULT (SYSDATETIMEOFFSET()) NOT NULL,
  [priv_modified_on] DATETIMEOFFSET(7) DEFAULT (SYSDATETIMEOFFSET()) NOT NULL
);
CREATE TABLE [dbo].[service_packages_dependencies] (
  [key_guid] UNIQUEIDENTIFIER NOT NULL,
  [ref_package_guid] UNIQUEIDENTIFIER NOT NULL,
  [ref_dependency_guid] UNIQUEIDENTIFIER NOT NULL,
  [priv_created_on] DATETIMEOFFSET(7) DEFAULT (SYSDATETIMEOFFSET()) NOT NULL,
  [priv_modified_on] DATETIMEOFFSET(7) DEFAULT (SYSDATETIMEOFFSET()) NOT NULL
);
CREATE TABLE [dbo].[service_packages_manifest] (
  [key_guid] UNIQUEIDENTIFIER NOT NULL,
  [ref_package_guid] UNIQUEIDENTIFIER NULL,
  [pub_name] NVARCHAR(256) NOT NULL,
  [pub_version] NVARCHAR(64) NOT NULL,
  [pub_last_version] NVARCHAR(64) NULL,
  [pub_is_sealed] BIT DEFAULT (0) NOT NULL,
  [priv_created_on] DATETIMEOFFSET(7) DEFAULT (SYSDATETIMEOFFSET()) NOT NULL,
  [priv_modified_on] DATETIMEOFFSET(7) DEFAULT (SYSDATETIMEOFFSET()) NOT NULL
);
CREATE TABLE [dbo].[service_packages_tables] (
  [key_guid] UNIQUEIDENTIFIER NOT NULL,
  [ref_package_guid] UNIQUEIDENTIFIER NULL,
  [ref_table_guid] UNIQUEIDENTIFIER NOT NULL,
  [priv_created_on] DATETIMEOFFSET(7) DEFAULT (SYSDATETIMEOFFSET()) NOT NULL,
  [priv_modified_on] DATETIMEOFFSET(7) DEFAULT (SYSDATETIMEOFFSET()) NOT NULL
);
CREATE TABLE [dbo].[service_security_entitlements] (
  [key_guid] UNIQUEIDENTIFIER NOT NULL,
  [ref_package_guid] UNIQUEIDENTIFIER NULL,
  [pub_name] NVARCHAR(64) NOT NULL,
  [pub_display] NVARCHAR(128) NOT NULL,
  [pub_notes] NVARCHAR(512) NULL,
  [priv_created_on] DATETIMEOFFSET(7) DEFAULT (SYSDATETIMEOFFSET()) NOT NULL,
  [priv_modified_on] DATETIMEOFFSET(7) DEFAULT (SYSDATETIMEOFFSET()) NOT NULL
);
CREATE TABLE [dbo].[service_security_roles] (
  [key_guid] UNIQUEIDENTIFIER NOT NULL,
  [ref_package_guid] UNIQUEIDENTIFIER NULL,
  [pub_name] NVARCHAR(64) NOT NULL,
  [pub_display] NVARCHAR(128) NOT NULL,
  [pub_notes] NVARCHAR(512) NULL,
  [priv_created_on] DATETIMEOFFSET(7) DEFAULT (SYSDATETIMEOFFSET()) NOT NULL,
  [priv_modified_on] DATETIMEOFFSET(7) DEFAULT (SYSDATETIMEOFFSET()) NOT NULL
);
CREATE TABLE [dbo].[service_security_roles_groups] (
  [key_guid] UNIQUEIDENTIFIER NOT NULL,
  [ref_package_guid] UNIQUEIDENTIFIER NULL,
  [ref_group_guid] UNIQUEIDENTIFIER NOT NULL,
  [ref_member_guid] UNIQUEIDENTIFIER NOT NULL,
  [priv_created_on] DATETIMEOFFSET(7) DEFAULT (SYSDATETIMEOFFSET()) NOT NULL,
  [priv_modified_on] DATETIMEOFFSET(7) DEFAULT (SYSDATETIMEOFFSET()) NOT NULL
);
CREATE TABLE [dbo].[service_system_configuration] (
  [key_guid] UNIQUEIDENTIFIER NOT NULL,
  [ref_package_guid] UNIQUEIDENTIFIER NULL,
  [pub_key] NVARCHAR(256) NOT NULL,
  [pub_value] NVARCHAR(MAX) NULL,
  [priv_created_on] DATETIMEOFFSET(7) DEFAULT (SYSDATETIMEOFFSET()) NOT NULL,
  [priv_modified_on] DATETIMEOFFSET(7) DEFAULT (SYSDATETIMEOFFSET()) NOT NULL
);
CREATE TABLE [dbo].[service_workflow_definitions] (
  [key_guid] UNIQUEIDENTIFIER NOT NULL,
  [ref_package_guid] UNIQUEIDENTIFIER NULL,
  [ref_disposition_enum_guid] UNIQUEIDENTIFIER NOT NULL,
  [ref_actor_guid] UNIQUEIDENTIFIER NOT NULL,
  [pub_name] NVARCHAR(64) NOT NULL,
  [pub_steps] NVARCHAR(MAX) NOT NULL,
  [pub_can_retry] BIT DEFAULT (1) NOT NULL,
  [pub_max_attempts] TINYINT DEFAULT (3) NOT NULL,
  [pub_notes] NVARCHAR(512) NULL,
  [priv_created_on] DATETIMEOFFSET(7) DEFAULT (SYSDATETIMEOFFSET()) NOT NULL,
  [priv_modified_on] DATETIMEOFFSET(7) DEFAULT (SYSDATETIMEOFFSET()) NOT NULL
);
CREATE TABLE [dbo].[system_accounts_clients] (
  [key_guid] UNIQUEIDENTIFIER NOT NULL,
  [ref_package_guid] UNIQUEIDENTIFIER NOT NULL,
  [pub_client_id] NVARCHAR(120) NOT NULL,
  [pub_name] NVARCHAR(128) NOT NULL,
  [pub_redirect_uris] NVARCHAR(MAX) NOT NULL,
  [pub_revoked_on] DATETIMEOFFSET(7) NULL,
  [ref_user_guid] UNIQUEIDENTIFIER NOT NULL,
  [ref_organization_guid] UNIQUEIDENTIFIER NOT NULL,
  [pub_record_number] BIGINT NOT NULL,
  [ref_issued_context_guid] UNIQUEIDENTIFIER NOT NULL,
  [pub_issued_on] DATETIMEOFFSET(7) NOT NULL,
  [priv_created_on] DATETIMEOFFSET(7) DEFAULT (SYSDATETIMEOFFSET()) NOT NULL,
  [priv_modified_on] DATETIMEOFFSET(7) DEFAULT (SYSDATETIMEOFFSET()) NOT NULL
);
CREATE TABLE [dbo].[system_accounts_entitlements] (
  [key_guid] UNIQUEIDENTIFIER NOT NULL,
  [ref_package_guid] UNIQUEIDENTIFIER NULL,
  [ref_user_guid] UNIQUEIDENTIFIER NOT NULL,
  [ref_entitlement_guid] UNIQUEIDENTIFIER NOT NULL,
  [ref_granted_context_guid] UNIQUEIDENTIFIER NOT NULL,
  [ref_revoked_context_guid] UNIQUEIDENTIFIER NULL,
  [pub_granted_on] DATETIMEOFFSET(7) NOT NULL,
  [pub_revoked_on] DATETIMEOFFSET(7) NULL,
  [priv_created_on] DATETIMEOFFSET(7) DEFAULT (SYSDATETIMEOFFSET()) NOT NULL,
  [priv_modified_on] DATETIMEOFFSET(7) DEFAULT (SYSDATETIMEOFFSET()) NOT NULL
);
CREATE TABLE [dbo].[system_accounts_identities] (
  [key_guid] UNIQUEIDENTIFIER NOT NULL,
  [ref_package_guid] UNIQUEIDENTIFIER NULL,
  [ref_user_guid] UNIQUEIDENTIFIER NOT NULL,
  [ref_provider_enum_guid] UNIQUEIDENTIFIER NOT NULL,
  [pub_subject] UNIQUEIDENTIFIER NOT NULL,
  [pub_tenant] NVARCHAR(64) NULL,
  [pub_last_login_on] DATETIMEOFFSET(7) NULL,
  [priv_created_on] DATETIMEOFFSET(7) DEFAULT (SYSDATETIMEOFFSET()) NOT NULL,
  [priv_modified_on] DATETIMEOFFSET(7) DEFAULT (SYSDATETIMEOFFSET()) NOT NULL
);
CREATE TABLE [dbo].[system_accounts_roles] (
  [key_guid] UNIQUEIDENTIFIER NOT NULL,
  [ref_package_guid] UNIQUEIDENTIFIER NULL,
  [ref_user_guid] UNIQUEIDENTIFIER NOT NULL,
  [ref_role_guid] UNIQUEIDENTIFIER NOT NULL,
  [ref_granted_context_guid] UNIQUEIDENTIFIER NOT NULL,
  [ref_revoked_context_guid] UNIQUEIDENTIFIER NULL,
  [pub_granted_on] DATETIMEOFFSET(7) NOT NULL,
  [pub_revoked_on] DATETIMEOFFSET(7) NULL,
  [priv_created_on] DATETIMEOFFSET(7) DEFAULT (SYSDATETIMEOFFSET()) NOT NULL,
  [priv_modified_on] DATETIMEOFFSET(7) DEFAULT (SYSDATETIMEOFFSET()) NOT NULL
);
CREATE TABLE [dbo].[system_accounts_sessions] (
  [key_guid] UNIQUEIDENTIFIER NOT NULL,
  [ref_package_guid] UNIQUEIDENTIFIER NULL,
  [ref_user_guid] UNIQUEIDENTIFIER NOT NULL,
  [ref_identity_guid] UNIQUEIDENTIFIER NOT NULL,
  [ref_channel_enum_guid] UNIQUEIDENTIFIER NOT NULL,
  [pub_fingerprint] NVARCHAR(128) NOT NULL,
  [pub_refresh_hash] NVARCHAR(64) NOT NULL,
  [pub_issued_on] DATETIMEOFFSET(7) NOT NULL,
  [pub_expires_on] DATETIMEOFFSET(7) NOT NULL,
  [pub_revoked_on] DATETIMEOFFSET(7) NULL,
  [ref_organization_guid] UNIQUEIDENTIFIER NOT NULL,
  [priv_created_on] DATETIMEOFFSET(7) DEFAULT (SYSDATETIMEOFFSET()) NOT NULL,
  [priv_modified_on] DATETIMEOFFSET(7) DEFAULT (SYSDATETIMEOFFSET()) NOT NULL
);
CREATE TABLE [dbo].[system_accounts_users] (
  [key_guid] UNIQUEIDENTIFIER NOT NULL,
  [ref_package_guid] UNIQUEIDENTIFIER NULL,
  [ref_kind_enum_guid] UNIQUEIDENTIFIER NOT NULL,
  [pub_email] NVARCHAR(256) NULL,
  [pub_display] NVARCHAR(128) NOT NULL,
  [pub_is_enabled] BIT DEFAULT (1) NOT NULL,
  [ref_organization_guid] UNIQUEIDENTIFIER NOT NULL,
  [priv_created_on] DATETIMEOFFSET(7) DEFAULT (SYSDATETIMEOFFSET()) NOT NULL,
  [priv_modified_on] DATETIMEOFFSET(7) DEFAULT (SYSDATETIMEOFFSET()) NOT NULL
);
CREATE TABLE [dbo].[system_audit_allocations] (
  [key_guid] UNIQUEIDENTIFIER NOT NULL,
  [ref_package_guid] UNIQUEIDENTIFIER NULL,
  [ref_sequence_guid] UNIQUEIDENTIFIER NOT NULL,
  [ref_module_guid] UNIQUEIDENTIFIER NOT NULL,
  [ref_consumer_guid] UNIQUEIDENTIFIER NULL,
  [ref_context_guid] UNIQUEIDENTIFIER NULL,
  [pub_number_from] BIGINT NOT NULL,
  [pub_number_to] BIGINT NOT NULL,
  [pub_issued_on] DATETIMEOFFSET(7) DEFAULT (SYSDATETIMEOFFSET()) NOT NULL,
  [priv_created_on] DATETIMEOFFSET(7) DEFAULT (SYSDATETIMEOFFSET()) NOT NULL,
  [priv_modified_on] DATETIMEOFFSET(7) DEFAULT (SYSDATETIMEOFFSET()) NOT NULL
);
CREATE TABLE [dbo].[system_audit_sequences] (
  [key_guid] UNIQUEIDENTIFIER NOT NULL,
  [ref_package_guid] UNIQUEIDENTIFIER NULL,
  [ref_kind_enum_guid] UNIQUEIDENTIFIER NOT NULL,
  [pub_name] NVARCHAR(64) NOT NULL,
  [pub_last_number] BIGINT DEFAULT (0) NOT NULL,
  [pub_allocation_size] INT DEFAULT (1) NOT NULL,
  [pub_notes] NVARCHAR(512) NULL,
  [priv_created_on] DATETIMEOFFSET(7) DEFAULT (SYSDATETIMEOFFSET()) NOT NULL,
  [priv_modified_on] DATETIMEOFFSET(7) DEFAULT (SYSDATETIMEOFFSET()) NOT NULL
);
CREATE TABLE [dbo].[system_audit_transactions] (
  [key_guid] UNIQUEIDENTIFIER NOT NULL,
  [ref_package_guid] UNIQUEIDENTIFIER NULL,
  [ref_context_guid] UNIQUEIDENTIFIER NOT NULL,
  [ref_table_guid] UNIQUEIDENTIFIER NOT NULL,
  [ref_kind_enum_guid] UNIQUEIDENTIFIER NOT NULL,
  [pub_record_number] BIGINT NOT NULL,
  [pub_logged_on] DATETIMEOFFSET(7) DEFAULT (SYSDATETIMEOFFSET()) NOT NULL,
  [pub_metadata] NVARCHAR(MAX) NULL,
  [priv_created_on] DATETIMEOFFSET(7) DEFAULT (SYSDATETIMEOFFSET()) NOT NULL,
  [priv_modified_on] DATETIMEOFFSET(7) DEFAULT (SYSDATETIMEOFFSET()) NOT NULL
);
CREATE TABLE [dbo].[system_discord_channels] (
  [key_guid] UNIQUEIDENTIFIER NOT NULL,
  [ref_package_guid] UNIQUEIDENTIFIER NULL,
  [ref_guild_guid] UNIQUEIDENTIFIER NULL,
  [ref_user_guid] UNIQUEIDENTIFIER NULL,
  [pub_channel_id] BIGINT NOT NULL,
  [pub_owner_id] BIGINT NULL,
  [pub_name] NVARCHAR(256) NOT NULL,
  [pub_type] NVARCHAR(32) NOT NULL,
  [pub_is_send] BIT DEFAULT (0) NOT NULL,
  [pub_is_monitor] BIT DEFAULT (0) NOT NULL,
  [pub_notes] NVARCHAR(512) NULL,
  [pub_seen_on] DATETIMEOFFSET(7) NOT NULL,
  [pub_removed_on] DATETIMEOFFSET(7) NULL,
  [priv_created_on] DATETIMEOFFSET(7) DEFAULT (SYSDATETIMEOFFSET()) NOT NULL,
  [priv_modified_on] DATETIMEOFFSET(7) DEFAULT (SYSDATETIMEOFFSET()) NOT NULL
);
CREATE TABLE [dbo].[system_discord_guilds] (
  [key_guid] UNIQUEIDENTIFIER NOT NULL,
  [ref_package_guid] UNIQUEIDENTIFIER NULL,
  [ref_organization_guid] UNIQUEIDENTIFIER NULL,
  [ref_owner_user_guid] UNIQUEIDENTIFIER NULL,
  [pub_guild_id] BIGINT NOT NULL,
  [pub_name] NVARCHAR(256) NOT NULL,
  [pub_owner_id] BIGINT NULL,
  [pub_region] NVARCHAR(128) NULL,
  [pub_member_count] INT NULL,
  [pub_notes] NVARCHAR(MAX) NULL,
  [pub_joined_on] DATETIMEOFFSET(7) NOT NULL,
  [pub_left_on] DATETIMEOFFSET(7) NULL,
  [priv_created_on] DATETIMEOFFSET(7) DEFAULT (SYSDATETIMEOFFSET()) NOT NULL,
  [priv_modified_on] DATETIMEOFFSET(7) DEFAULT (SYSDATETIMEOFFSET()) NOT NULL
);
CREATE TABLE [dbo].[system_organizations] (
  [key_guid] UNIQUEIDENTIFIER NOT NULL,
  [ref_package_guid] UNIQUEIDENTIFIER NULL,
  [ref_kind_enum_guid] UNIQUEIDENTIFIER NOT NULL,
  [pub_external_id] NVARCHAR(256) NOT NULL,
  [pub_name] NVARCHAR(256) NOT NULL,
  [pub_notes] NVARCHAR(512) NULL,
  [priv_created_on] DATETIMEOFFSET(7) DEFAULT (SYSDATETIMEOFFSET()) NOT NULL,
  [priv_modified_on] DATETIMEOFFSET(7) DEFAULT (SYSDATETIMEOFFSET()) NOT NULL
);
CREATE TABLE [dbo].[system_organizations_members] (
  [key_guid] UNIQUEIDENTIFIER NOT NULL,
  [ref_package_guid] UNIQUEIDENTIFIER NULL,
  [ref_organization_guid] UNIQUEIDENTIFIER NOT NULL,
  [ref_user_guid] UNIQUEIDENTIFIER NOT NULL,
  [pub_joined_on] DATETIMEOFFSET(7) NOT NULL,
  [pub_left_on] DATETIMEOFFSET(7) NULL,
  [ref_role_enum_guid] UNIQUEIDENTIFIER NOT NULL,
  [pub_record_number] BIGINT NOT NULL,
  [priv_created_on] DATETIMEOFFSET(7) DEFAULT (SYSDATETIMEOFFSET()) NOT NULL,
  [priv_modified_on] DATETIMEOFFSET(7) DEFAULT (SYSDATETIMEOFFSET()) NOT NULL
);
CREATE TABLE [dbo].[system_security_contexts] (
  [key_guid] UNIQUEIDENTIFIER NOT NULL,
  [ref_package_guid] UNIQUEIDENTIFIER NULL,
  [ref_actor_guid] UNIQUEIDENTIFIER NOT NULL,
  [ref_principal_guid] UNIQUEIDENTIFIER NOT NULL,
  [ref_parent_context_guid] UNIQUEIDENTIFIER NULL,
  [ref_channel_enum_guid] UNIQUEIDENTIFIER NOT NULL,
  [ref_host_guid] UNIQUEIDENTIFIER NOT NULL,
  [ref_instance_guid] UNIQUEIDENTIFIER NOT NULL,
  [pub_sealed] BIT NOT NULL,
  [pub_issued_on] DATETIMEOFFSET(7) DEFAULT (SYSDATETIMEOFFSET()) NOT NULL,
  [pub_notes] NVARCHAR(512) NULL,
  [ref_organization_guid] UNIQUEIDENTIFIER NOT NULL,
  [priv_created_on] DATETIMEOFFSET(7) DEFAULT (SYSDATETIMEOFFSET()) NOT NULL,
  [priv_modified_on] DATETIMEOFFSET(7) DEFAULT (SYSDATETIMEOFFSET()) NOT NULL
);
CREATE TABLE [dbo].[system_security_denials] (
  [key_guid] UNIQUEIDENTIFIER NOT NULL,
  [ref_package_guid] UNIQUEIDENTIFIER NULL,
  [ref_context_guid] UNIQUEIDENTIFIER NOT NULL,
  [ref_layer_enum_guid] UNIQUEIDENTIFIER NOT NULL,
  [ref_reason_enum_guid] UNIQUEIDENTIFIER NOT NULL,
  [ref_host_guid] UNIQUEIDENTIFIER NOT NULL,
  [pub_subject] NVARCHAR(256) NOT NULL,
  [pub_occurred_on] DATETIMEOFFSET(7) DEFAULT (SYSDATETIMEOFFSET()) NOT NULL,
  [priv_created_on] DATETIMEOFFSET(7) DEFAULT (SYSDATETIMEOFFSET()) NOT NULL,
  [priv_modified_on] DATETIMEOFFSET(7) DEFAULT (SYSDATETIMEOFFSET()) NOT NULL
);
CREATE TABLE [dbo].[system_workflow_history] (
  [key_guid] UNIQUEIDENTIFIER NOT NULL,
  [ref_package_guid] UNIQUEIDENTIFIER NULL,
  [ref_definition_guid] UNIQUEIDENTIFIER NOT NULL,
  [ref_instance_guid] UNIQUEIDENTIFIER NOT NULL,
  [ref_host_guid] UNIQUEIDENTIFIER NOT NULL,
  [ref_principal_guid] UNIQUEIDENTIFIER NULL,
  [ref_status_enum_guid] UNIQUEIDENTIFIER NOT NULL,
  [ref_disposition_enum_guid] UNIQUEIDENTIFIER NOT NULL,
  [ref_actor_guid] UNIQUEIDENTIFIER NOT NULL,
  [ref_context_guid] UNIQUEIDENTIFIER NULL,
  [pub_name] NVARCHAR(64) NOT NULL,
  [pub_batch_number] BIGINT NOT NULL,
  [pub_attempts] TINYINT NOT NULL,
  [pub_started_on] DATETIMEOFFSET(7) NOT NULL,
  [pub_finished_on] DATETIMEOFFSET(7) NOT NULL,
  [pub_duration_ms] INT NOT NULL,
  [pub_error] NVARCHAR(MAX) NULL,
  [priv_created_on] DATETIMEOFFSET(7) DEFAULT (SYSDATETIMEOFFSET()) NOT NULL,
  [priv_modified_on] DATETIMEOFFSET(7) DEFAULT (SYSDATETIMEOFFSET()) NOT NULL
);
CREATE TABLE [dbo].[system_workflow_queue] (
  [key_guid] UNIQUEIDENTIFIER NOT NULL,
  [ref_package_guid] UNIQUEIDENTIFIER NULL,
  [ref_definition_guid] UNIQUEIDENTIFIER NOT NULL,
  [ref_status_enum_guid] UNIQUEIDENTIFIER NOT NULL,
  [ref_disposition_enum_guid] UNIQUEIDENTIFIER NOT NULL,
  [ref_principal_guid] UNIQUEIDENTIFIER NOT NULL,
  [ref_context_guid] UNIQUEIDENTIFIER NULL,
  [pub_batch_number] BIGINT NOT NULL,
  [pub_steps] NVARCHAR(MAX) NOT NULL,
  [pub_can_retry] BIT DEFAULT (1) NOT NULL,
  [pub_max_attempts] TINYINT DEFAULT (3) NOT NULL,
  [pub_attempts] TINYINT DEFAULT (0) NOT NULL,
  [pub_started_on] DATETIMEOFFSET(7) NULL,
  [pub_finished_on] DATETIMEOFFSET(7) NULL,
  [pub_error] NVARCHAR(MAX) NULL,
  [priv_created_on] DATETIMEOFFSET(7) DEFAULT (SYSDATETIMEOFFSET()) NOT NULL,
  [priv_modified_on] DATETIMEOFFSET(7) DEFAULT (SYSDATETIMEOFFSET()) NOT NULL
);
CREATE TABLE [etg].[components] (
  [key_guid] UNIQUEIDENTIFIER NOT NULL,
  [ref_package_guid] UNIQUEIDENTIFIER NULL,
  [pub_name] NVARCHAR(128) NOT NULL,
  [pub_notes] NVARCHAR(512) NOT NULL,
  [priv_created_on] DATETIMEOFFSET(7) DEFAULT (SYSDATETIMEOFFSET()) NOT NULL,
  [priv_modified_on] DATETIMEOFFSET(7) DEFAULT (SYSDATETIMEOFFSET()) NOT NULL
);
CREATE TABLE [etg].[components_dependencies] (
  [key_guid] UNIQUEIDENTIFIER NOT NULL,
  [ref_component_guid] UNIQUEIDENTIFIER NOT NULL,
  [ref_dependency_guid] UNIQUEIDENTIFIER NOT NULL,
  [ref_kind_enum_guid] UNIQUEIDENTIFIER NOT NULL,
  [ref_package_guid] UNIQUEIDENTIFIER NULL,
  [priv_created_on] DATETIMEOFFSET(7) DEFAULT (SYSDATETIMEOFFSET()) NOT NULL,
  [priv_modified_on] DATETIMEOFFSET(7) DEFAULT (SYSDATETIMEOFFSET()) NOT NULL
);
CREATE TABLE [etg].[db_columns] (
  [key_guid] UNIQUEIDENTIFIER NOT NULL,
  [ref_table_guid] UNIQUEIDENTIFIER NOT NULL,
  [ref_type_guid] UNIQUEIDENTIFIER NOT NULL,
  [ref_package_guid] UNIQUEIDENTIFIER NULL,
  [pub_name] NVARCHAR(128) NOT NULL,
  [pub_ordinal] INT NOT NULL,
  [pub_is_nullable] BIT DEFAULT (0) NOT NULL,
  [pub_default_value] NVARCHAR(512) NULL,
  [pub_max_length] INT NULL,
  [pub_exclude_element] BIT DEFAULT (0) NOT NULL,
  [priv_created_on] DATETIMEOFFSET(7) DEFAULT (SYSDATETIMEOFFSET()) NOT NULL,
  [priv_modified_on] DATETIMEOFFSET(7) DEFAULT (SYSDATETIMEOFFSET()) NOT NULL
);
CREATE TABLE [etg].[db_constraints] (
  [key_guid] UNIQUEIDENTIFIER NOT NULL,
  [ref_table_guid] UNIQUEIDENTIFIER NOT NULL,
  [ref_kind_enum_guid] UNIQUEIDENTIFIER NOT NULL,
  [ref_referenced_table_guid] UNIQUEIDENTIFIER NULL,
  [ref_package_guid] UNIQUEIDENTIFIER NULL,
  [pub_name] NVARCHAR(256) NOT NULL,
  [pub_expression] NVARCHAR(MAX) NULL,
  [pub_is_clustered] BIT DEFAULT (0) NOT NULL,
  [pub_delete_disposition] TINYINT NULL,
  [priv_created_on] DATETIMEOFFSET(7) DEFAULT (SYSDATETIMEOFFSET()) NOT NULL,
  [priv_modified_on] DATETIMEOFFSET(7) DEFAULT (SYSDATETIMEOFFSET()) NOT NULL
);
CREATE TABLE [etg].[db_constraints_columns] (
  [key_guid] UNIQUEIDENTIFIER NOT NULL,
  [ref_constraint_guid] UNIQUEIDENTIFIER NOT NULL,
  [ref_column_guid] UNIQUEIDENTIFIER NOT NULL,
  [ref_referenced_column_guid] UNIQUEIDENTIFIER NULL,
  [ref_package_guid] UNIQUEIDENTIFIER NULL,
  [pub_ordinal] INT NOT NULL,
  [priv_created_on] DATETIMEOFFSET(7) DEFAULT (SYSDATETIMEOFFSET()) NOT NULL,
  [priv_modified_on] DATETIMEOFFSET(7) DEFAULT (SYSDATETIMEOFFSET()) NOT NULL
);
CREATE TABLE [etg].[db_indexes] (
  [key_guid] UNIQUEIDENTIFIER NOT NULL,
  [ref_table_guid] UNIQUEIDENTIFIER NOT NULL,
  [ref_package_guid] UNIQUEIDENTIFIER NULL,
  [pub_name] NVARCHAR(256) NOT NULL,
  [pub_is_unique] BIT DEFAULT (0) NOT NULL,
  [pub_is_clustered] BIT DEFAULT (0) NOT NULL,
  [priv_created_on] DATETIMEOFFSET(7) DEFAULT (SYSDATETIMEOFFSET()) NOT NULL,
  [priv_modified_on] DATETIMEOFFSET(7) DEFAULT (SYSDATETIMEOFFSET()) NOT NULL
);
CREATE TABLE [etg].[db_indexes_columns] (
  [key_guid] UNIQUEIDENTIFIER NOT NULL,
  [ref_index_guid] UNIQUEIDENTIFIER NOT NULL,
  [ref_column_guid] UNIQUEIDENTIFIER NOT NULL,
  [ref_package_guid] UNIQUEIDENTIFIER NULL,
  [pub_ordinal] INT NOT NULL,
  [pub_is_descending] BIT DEFAULT (0) NOT NULL,
  [pub_is_included] BIT DEFAULT (0) NOT NULL,
  [priv_created_on] DATETIMEOFFSET(7) DEFAULT (SYSDATETIMEOFFSET()) NOT NULL,
  [priv_modified_on] DATETIMEOFFSET(7) DEFAULT (SYSDATETIMEOFFSET()) NOT NULL
);
CREATE TABLE [etg].[db_operations] (
  [key_guid] UNIQUEIDENTIFIER NOT NULL,
  [ref_input_model_guid] UNIQUEIDENTIFIER NULL,
  [ref_output_model_guid] UNIQUEIDENTIFIER NULL,
  [ref_package_guid] UNIQUEIDENTIFIER NULL,
  [pub_op] NVARCHAR(128) NOT NULL,
  [pub_query_mssql] NVARCHAR(MAX) NULL,
  [pub_query_postgres] NVARCHAR(MAX) NULL,
  [pub_query_mysql] NVARCHAR(MAX) NULL,
  [pub_bootstrap_element] BIT DEFAULT (0) NOT NULL,
  [pub_notes] NVARCHAR(512) NULL,
  [priv_created_on] DATETIMEOFFSET(7) DEFAULT (SYSDATETIMEOFFSET()) NOT NULL,
  [priv_modified_on] DATETIMEOFFSET(7) DEFAULT (SYSDATETIMEOFFSET()) NOT NULL
);
CREATE TABLE [etg].[db_operations_models] (
  [key_guid] UNIQUEIDENTIFIER NOT NULL,
  [ref_package_guid] UNIQUEIDENTIFIER NULL,
  [pub_name] NVARCHAR(128) NOT NULL,
  [pub_notes] NVARCHAR(512) NULL,
  [priv_created_on] DATETIMEOFFSET(7) DEFAULT (SYSDATETIMEOFFSET()) NOT NULL,
  [priv_modified_on] DATETIMEOFFSET(7) DEFAULT (SYSDATETIMEOFFSET()) NOT NULL
);
CREATE TABLE [etg].[db_operations_models_fields] (
  [key_guid] UNIQUEIDENTIFIER NOT NULL,
  [ref_model_guid] UNIQUEIDENTIFIER NOT NULL,
  [ref_type_guid] UNIQUEIDENTIFIER NOT NULL,
  [ref_package_guid] UNIQUEIDENTIFIER NULL,
  [pub_name] NVARCHAR(128) NOT NULL,
  [pub_ordinal] INT NOT NULL,
  [pub_is_nullable] BIT DEFAULT (0) NOT NULL,
  [pub_default_value] NVARCHAR(512) NULL,
  [pub_max_length] INT NULL,
  [pub_exclude_element] BIT DEFAULT (0) NOT NULL,
  [priv_created_on] DATETIMEOFFSET(7) DEFAULT (SYSDATETIMEOFFSET()) NOT NULL,
  [priv_modified_on] DATETIMEOFFSET(7) DEFAULT (SYSDATETIMEOFFSET()) NOT NULL
);
CREATE TABLE [etg].[db_procedures] (
  [key_guid] UNIQUEIDENTIFIER NOT NULL,
  [ref_package_guid] UNIQUEIDENTIFIER NULL,
  [pub_schema] NVARCHAR(128) NOT NULL,
  [pub_name] NVARCHAR(128) NOT NULL,
  [pub_body_mssql] NVARCHAR(MAX) NOT NULL,
  [pub_body_postgres] NVARCHAR(MAX) NULL,
  [pub_body_mysql] NVARCHAR(MAX) NULL,
  [pub_notes] NVARCHAR(512) NULL,
  [priv_created_on] DATETIMEOFFSET(7) DEFAULT (SYSDATETIMEOFFSET()) NOT NULL,
  [priv_modified_on] DATETIMEOFFSET(7) DEFAULT (SYSDATETIMEOFFSET()) NOT NULL
);
CREATE TABLE [etg].[db_tables] (
  [key_guid] UNIQUEIDENTIFIER NOT NULL,
  [ref_package_guid] UNIQUEIDENTIFIER NULL,
  [pub_schema] NVARCHAR(64) DEFAULT ('dbo') NOT NULL,
  [pub_name] NVARCHAR(128) NOT NULL,
  [pub_alias] NVARCHAR(128) NOT NULL,
  [pub_seed_element] TINYINT DEFAULT (0) NOT NULL,
  [priv_created_on] DATETIMEOFFSET(7) DEFAULT (SYSDATETIMEOFFSET()) NOT NULL,
  [priv_modified_on] DATETIMEOFFSET(7) DEFAULT (SYSDATETIMEOFFSET()) NOT NULL
);
CREATE TABLE [etg].[entrypoints] (
  [key_guid] UNIQUEIDENTIFIER NOT NULL,
  [ref_engine_enum_guid] UNIQUEIDENTIFIER NOT NULL,
  [ref_module_guid] UNIQUEIDENTIFIER NOT NULL,
  [ref_package_guid] UNIQUEIDENTIFIER NULL,
  [pub_name] NVARCHAR(128) NOT NULL,
  [pub_app] NVARCHAR(128) NOT NULL,
  [pub_command] NVARCHAR(512) NOT NULL,
  [pub_host] NVARCHAR(256) NOT NULL,
  [pub_port] INT NOT NULL,
  [pub_is_deployed] BIT DEFAULT (0) NOT NULL,
  [pub_notes] NVARCHAR(512) NULL,
  [priv_created_on] DATETIMEOFFSET(7) DEFAULT (SYSDATETIMEOFFSET()) NOT NULL,
  [priv_modified_on] DATETIMEOFFSET(7) DEFAULT (SYSDATETIMEOFFSET()) NOT NULL
);
CREATE TABLE [etg].[http_routes] (
  [key_guid] UNIQUEIDENTIFIER NOT NULL,
  [ref_module_guid] UNIQUEIDENTIFIER NOT NULL,
  [ref_kind_enum_guid] UNIQUEIDENTIFIER NOT NULL,
  [ref_mode_enum_guid] UNIQUEIDENTIFIER NOT NULL,
  [ref_ecosystem_enum_guid] UNIQUEIDENTIFIER NOT NULL,
  [ref_package_guid] UNIQUEIDENTIFIER NOT NULL,
  [pub_ordinal] INT NOT NULL,
  [pub_path] NVARCHAR(256) NOT NULL,
  [pub_name] NVARCHAR(128) NOT NULL,
  [pub_notes] NVARCHAR(512) NULL,
  [priv_created_on] DATETIMEOFFSET(7) DEFAULT (SYSDATETIMEOFFSET()) NOT NULL,
  [priv_modified_on] DATETIMEOFFSET(7) DEFAULT (SYSDATETIMEOFFSET()) NOT NULL
);
CREATE TABLE [etg].[http_routes_methods] (
  [key_guid] UNIQUEIDENTIFIER NOT NULL,
  [ref_route_guid] UNIQUEIDENTIFIER NOT NULL,
  [ref_method_enum_guid] UNIQUEIDENTIFIER NOT NULL,
  [ref_package_guid] UNIQUEIDENTIFIER NOT NULL,
  [priv_created_on] DATETIMEOFFSET(7) DEFAULT (SYSDATETIMEOFFSET()) NOT NULL,
  [priv_modified_on] DATETIMEOFFSET(7) DEFAULT (SYSDATETIMEOFFSET()) NOT NULL
);
CREATE TABLE [etg].[http_routes_models] (
  [key_guid] UNIQUEIDENTIFIER NOT NULL,
  [ref_route_guid] UNIQUEIDENTIFIER NOT NULL,
  [ref_request_enum_guid] UNIQUEIDENTIFIER NOT NULL,
  [ref_response_enum_guid] UNIQUEIDENTIFIER NOT NULL,
  [ref_input_model_guid] UNIQUEIDENTIFIER NOT NULL,
  [ref_output_model_guid] UNIQUEIDENTIFIER NOT NULL,
  [ref_package_guid] UNIQUEIDENTIFIER NOT NULL,
  [pub_notes] NVARCHAR(512) NULL,
  [priv_created_on] DATETIMEOFFSET(7) DEFAULT (SYSDATETIMEOFFSET()) NOT NULL,
  [priv_modified_on] DATETIMEOFFSET(7) DEFAULT (SYSDATETIMEOFFSET()) NOT NULL
);
CREATE TABLE [etg].[http_routes_modules_functions] (
  [key_guid] UNIQUEIDENTIFIER NOT NULL,
  [ref_route_guid] UNIQUEIDENTIFIER NOT NULL,
  [ref_module_function_guid] UNIQUEIDENTIFIER NOT NULL,
  [ref_package_guid] UNIQUEIDENTIFIER NOT NULL,
  [priv_created_on] DATETIMEOFFSET(7) DEFAULT (SYSDATETIMEOFFSET()) NOT NULL,
  [priv_modified_on] DATETIMEOFFSET(7) DEFAULT (SYSDATETIMEOFFSET()) NOT NULL
);
CREATE TABLE [etg].[http_routes_urn_functions] (
  [key_guid] UNIQUEIDENTIFIER NOT NULL,
  [ref_route_guid] UNIQUEIDENTIFIER NOT NULL,
  [ref_urn_function_guid] UNIQUEIDENTIFIER NOT NULL,
  [ref_request_enum_guid] UNIQUEIDENTIFIER NOT NULL,
  [ref_response_enum_guid] UNIQUEIDENTIFIER NOT NULL,
  [ref_package_guid] UNIQUEIDENTIFIER NOT NULL,
  [priv_created_on] DATETIMEOFFSET(7) DEFAULT (SYSDATETIMEOFFSET()) NOT NULL,
  [priv_modified_on] DATETIMEOFFSET(7) DEFAULT (SYSDATETIMEOFFSET()) NOT NULL
);
CREATE TABLE [etg].[modules] (
  [key_guid] UNIQUEIDENTIFIER NOT NULL,
  [ref_component_guid] UNIQUEIDENTIFIER NULL,
  [ref_role_enum_guid] UNIQUEIDENTIFIER NULL,
  [ref_package_guid] UNIQUEIDENTIFIER NULL,
  [pub_name] NVARCHAR(128) NOT NULL,
  [pub_is_abstract] BIT DEFAULT (0) NOT NULL,
  [pub_notes] NVARCHAR(512) NULL,
  [priv_created_on] DATETIMEOFFSET(7) DEFAULT (SYSDATETIMEOFFSET()) NOT NULL,
  [priv_modified_on] DATETIMEOFFSET(7) DEFAULT (SYSDATETIMEOFFSET()) NOT NULL
);
CREATE TABLE [etg].[modules_db_operations] (
  [key_guid] UNIQUEIDENTIFIER NOT NULL,
  [ref_module_guid] UNIQUEIDENTIFIER NOT NULL,
  [ref_operation_guid] UNIQUEIDENTIFIER NOT NULL,
  [ref_package_guid] UNIQUEIDENTIFIER NOT NULL,
  [priv_created_on] DATETIMEOFFSET(7) DEFAULT (SYSDATETIMEOFFSET()) NOT NULL,
  [priv_modified_on] DATETIMEOFFSET(7) DEFAULT (SYSDATETIMEOFFSET()) NOT NULL
);
CREATE TABLE [etg].[modules_dependencies] (
  [key_guid] UNIQUEIDENTIFIER NOT NULL,
  [ref_module_guid] UNIQUEIDENTIFIER NOT NULL,
  [ref_dependency_guid] UNIQUEIDENTIFIER NOT NULL,
  [ref_kind_enum_guid] UNIQUEIDENTIFIER NOT NULL,
  [ref_package_guid] UNIQUEIDENTIFIER NULL,
  [priv_created_on] DATETIMEOFFSET(7) DEFAULT (SYSDATETIMEOFFSET()) NOT NULL,
  [priv_modified_on] DATETIMEOFFSET(7) DEFAULT (SYSDATETIMEOFFSET()) NOT NULL
);
CREATE TABLE [etg].[modules_functions] (
  [key_guid] UNIQUEIDENTIFIER NOT NULL,
  [ref_module_guid] UNIQUEIDENTIFIER NOT NULL,
  [ref_input_model_guid] UNIQUEIDENTIFIER NOT NULL,
  [ref_output_model_guid] UNIQUEIDENTIFIER NOT NULL,
  [ref_package_guid] UNIQUEIDENTIFIER NULL,
  [pub_name] NVARCHAR(128) NOT NULL,
  [pub_is_async] BIT DEFAULT (0) NOT NULL,
  [pub_notes] NVARCHAR(512) NULL,
  [priv_created_on] DATETIMEOFFSET(7) DEFAULT (SYSDATETIMEOFFSET()) NOT NULL,
  [priv_modified_on] DATETIMEOFFSET(7) DEFAULT (SYSDATETIMEOFFSET()) NOT NULL
);
CREATE TABLE [etg].[modules_models] (
  [key_guid] UNIQUEIDENTIFIER NOT NULL,
  [ref_package_guid] UNIQUEIDENTIFIER NULL,
  [pub_name] NVARCHAR(128) NOT NULL,
  [pub_notes] NVARCHAR(512) NULL,
  [priv_created_on] DATETIMEOFFSET(7) DEFAULT (SYSDATETIMEOFFSET()) NOT NULL,
  [priv_modified_on] DATETIMEOFFSET(7) DEFAULT (SYSDATETIMEOFFSET()) NOT NULL
);
CREATE TABLE [etg].[modules_models_fields] (
  [key_guid] UNIQUEIDENTIFIER NOT NULL,
  [ref_model_guid] UNIQUEIDENTIFIER NOT NULL,
  [ref_type_guid] UNIQUEIDENTIFIER NULL,
  [ref_type_model_guid] UNIQUEIDENTIFIER NULL,
  [ref_package_guid] UNIQUEIDENTIFIER NULL,
  [pub_name] NVARCHAR(128) NOT NULL,
  [pub_ordinal] INT NOT NULL,
  [pub_is_nullable] BIT DEFAULT (0) NOT NULL,
  [pub_is_collection] BIT DEFAULT (0) NOT NULL,
  [pub_default_value] NVARCHAR(512) NULL,
  [pub_max_length] INT NULL,
  [priv_created_on] DATETIMEOFFSET(7) DEFAULT (SYSDATETIMEOFFSET()) NOT NULL,
  [priv_modified_on] DATETIMEOFFSET(7) DEFAULT (SYSDATETIMEOFFSET()) NOT NULL
);
CREATE TABLE [etg].[primitives_enums] (
  [key_guid] UNIQUEIDENTIFIER NOT NULL,
  [ref_enum_type_guid] UNIQUEIDENTIFIER NOT NULL,
  [ref_package_guid] UNIQUEIDENTIFIER NULL,
  [pub_name] NVARCHAR(128) NOT NULL,
  [pub_value] TINYINT NOT NULL,
  [pub_notes] NVARCHAR(512) NULL,
  [priv_created_on] DATETIMEOFFSET(7) DEFAULT (SYSDATETIMEOFFSET()) NOT NULL,
  [priv_modified_on] DATETIMEOFFSET(7) DEFAULT (SYSDATETIMEOFFSET()) NOT NULL
);
CREATE TABLE [etg].[primitives_enums_types] (
  [key_guid] UNIQUEIDENTIFIER NOT NULL,
  [ref_package_guid] UNIQUEIDENTIFIER NULL,
  [pub_name] NVARCHAR(128) NOT NULL,
  [pub_notes] NVARCHAR(512) NULL,
  [priv_created_on] DATETIMEOFFSET(7) DEFAULT (SYSDATETIMEOFFSET()) NOT NULL,
  [priv_modified_on] DATETIMEOFFSET(7) DEFAULT (SYSDATETIMEOFFSET()) NOT NULL
);
CREATE TABLE [etg].[primitives_libraries] (
  [key_guid] UNIQUEIDENTIFIER NOT NULL,
  [ref_package_guid] UNIQUEIDENTIFIER NULL,
  [pub_name] NVARCHAR(128) NOT NULL,
  [pub_version] NVARCHAR(32) NOT NULL,
  [pub_is_dev_library] BIT DEFAULT (0) NOT NULL,
  [pub_project_url] NVARCHAR(512) NULL,
  [pub_advisory_ref] NVARCHAR(256) NULL,
  [pub_notes] NVARCHAR(MAX) NULL,
  [priv_created_on] DATETIMEOFFSET(7) DEFAULT (SYSDATETIMEOFFSET()) NOT NULL,
  [priv_modified_on] DATETIMEOFFSET(7) DEFAULT (SYSDATETIMEOFFSET()) NOT NULL
);
CREATE TABLE [etg].[primitives_libraries_functions] (
  [key_guid] UNIQUEIDENTIFIER NOT NULL,
  [ref_library_guid] UNIQUEIDENTIFIER NOT NULL,
  [ref_input_model_guid] UNIQUEIDENTIFIER NOT NULL,
  [ref_output_model_guid] UNIQUEIDENTIFIER NOT NULL,
  [ref_package_guid] UNIQUEIDENTIFIER NULL,
  [pub_name] NVARCHAR(256) NOT NULL,
  [pub_is_async] BIT DEFAULT (0) NOT NULL,
  [pub_notes] NVARCHAR(512) NULL,
  [priv_created_on] DATETIMEOFFSET(7) DEFAULT (SYSDATETIMEOFFSET()) NOT NULL,
  [priv_modified_on] DATETIMEOFFSET(7) DEFAULT (SYSDATETIMEOFFSET()) NOT NULL
);
CREATE TABLE [etg].[primitives_libraries_hashes] (
  [key_guid] UNIQUEIDENTIFIER NOT NULL,
  [ref_library_guid] UNIQUEIDENTIFIER NOT NULL,
  [ref_package_guid] UNIQUEIDENTIFIER NULL,
  [pub_artifact] NVARCHAR(256) NOT NULL,
  [pub_algorithm] NVARCHAR(16) NOT NULL,
  [pub_hash] NVARCHAR(128) NOT NULL,
  [priv_created_on] DATETIMEOFFSET(7) DEFAULT (SYSDATETIMEOFFSET()) NOT NULL,
  [priv_modified_on] DATETIMEOFFSET(7) DEFAULT (SYSDATETIMEOFFSET()) NOT NULL
);
CREATE TABLE [etg].[primitives_libraries_models] (
  [key_guid] UNIQUEIDENTIFIER NOT NULL,
  [ref_package_guid] UNIQUEIDENTIFIER NULL,
  [pub_name] NVARCHAR(128) NOT NULL,
  [pub_notes] NVARCHAR(512) NULL,
  [priv_created_on] DATETIMEOFFSET(7) DEFAULT (SYSDATETIMEOFFSET()) NOT NULL,
  [priv_modified_on] DATETIMEOFFSET(7) DEFAULT (SYSDATETIMEOFFSET()) NOT NULL
);
CREATE TABLE [etg].[primitives_libraries_models_fields] (
  [key_guid] UNIQUEIDENTIFIER NOT NULL,
  [ref_model_guid] UNIQUEIDENTIFIER NOT NULL,
  [ref_type_guid] UNIQUEIDENTIFIER NULL,
  [ref_type_model_guid] UNIQUEIDENTIFIER NULL,
  [ref_package_guid] UNIQUEIDENTIFIER NULL,
  [pub_name] NVARCHAR(128) NOT NULL,
  [pub_ordinal] INT NOT NULL,
  [pub_is_nullable] BIT DEFAULT (0) NOT NULL,
  [pub_is_collection] BIT DEFAULT (0) NOT NULL,
  [pub_default_value] NVARCHAR(512) NULL,
  [pub_max_length] INT NULL,
  [priv_created_on] DATETIMEOFFSET(7) DEFAULT (SYSDATETIMEOFFSET()) NOT NULL,
  [priv_modified_on] DATETIMEOFFSET(7) DEFAULT (SYSDATETIMEOFFSET()) NOT NULL
);
CREATE TABLE [etg].[urn_domains] (
  [key_guid] UNIQUEIDENTIFIER NOT NULL,
  [ref_module_guid] UNIQUEIDENTIFIER NULL,
  [ref_package_guid] UNIQUEIDENTIFIER NULL,
  [pub_name] NVARCHAR(64) NOT NULL,
  [pub_notes] NVARCHAR(512) NULL,
  [priv_created_on] DATETIMEOFFSET(7) DEFAULT (SYSDATETIMEOFFSET()) NOT NULL,
  [priv_modified_on] DATETIMEOFFSET(7) DEFAULT (SYSDATETIMEOFFSET()) NOT NULL
);
CREATE TABLE [etg].[urn_domains_roles] (
  [key_guid] UNIQUEIDENTIFIER NOT NULL,
  [ref_domain_guid] UNIQUEIDENTIFIER NOT NULL,
  [ref_role_guid] UNIQUEIDENTIFIER NOT NULL,
  [ref_package_guid] UNIQUEIDENTIFIER NULL,
  [priv_created_on] DATETIMEOFFSET(7) DEFAULT (SYSDATETIMEOFFSET()) NOT NULL,
  [priv_modified_on] DATETIMEOFFSET(7) DEFAULT (SYSDATETIMEOFFSET()) NOT NULL
);
CREATE TABLE [etg].[urn_functions] (
  [key_guid] UNIQUEIDENTIFIER NOT NULL,
  [ref_namespace_guid] UNIQUEIDENTIFIER NOT NULL,
  [ref_domain_guid] UNIQUEIDENTIFIER NOT NULL,
  [ref_subdomain_guid] UNIQUEIDENTIFIER NOT NULL,
  [ref_module_function_guid] UNIQUEIDENTIFIER NULL,
  [ref_package_guid] UNIQUEIDENTIFIER NULL,
  [pub_name] NVARCHAR(128) NOT NULL,
  [pub_version] TINYINT DEFAULT (1) NOT NULL,
  [pub_notes] NVARCHAR(512) NULL,
  [priv_created_on] DATETIMEOFFSET(7) DEFAULT (SYSDATETIMEOFFSET()) NOT NULL,
  [priv_modified_on] DATETIMEOFFSET(7) DEFAULT (SYSDATETIMEOFFSET()) NOT NULL
);
CREATE TABLE [etg].[urn_functions_channels] (
  [key_guid] UNIQUEIDENTIFIER NOT NULL,
  [ref_function_guid] UNIQUEIDENTIFIER NOT NULL,
  [ref_channel_enum_guid] UNIQUEIDENTIFIER NOT NULL,
  [ref_package_guid] UNIQUEIDENTIFIER NOT NULL,
  [pub_description] NVARCHAR(MAX) NOT NULL,
  [priv_created_on] DATETIMEOFFSET(7) DEFAULT (SYSDATETIMEOFFSET()) NOT NULL,
  [priv_modified_on] DATETIMEOFFSET(7) DEFAULT (SYSDATETIMEOFFSET()) NOT NULL
);
CREATE TABLE [etg].[urn_namespaces] (
  [key_guid] UNIQUEIDENTIFIER NOT NULL,
  [ref_module_guid] UNIQUEIDENTIFIER NULL,
  [ref_package_guid] UNIQUEIDENTIFIER NULL,
  [pub_name] NVARCHAR(16) NOT NULL,
  [pub_notes] NVARCHAR(512) NULL,
  [priv_created_on] DATETIMEOFFSET(7) DEFAULT (SYSDATETIMEOFFSET()) NOT NULL,
  [priv_modified_on] DATETIMEOFFSET(7) DEFAULT (SYSDATETIMEOFFSET()) NOT NULL
);
CREATE TABLE [etg].[urn_subdomains] (
  [key_guid] UNIQUEIDENTIFIER NOT NULL,
  [ref_module_guid] UNIQUEIDENTIFIER NULL,
  [ref_package_guid] UNIQUEIDENTIFIER NULL,
  [pub_name] NVARCHAR(64) NOT NULL,
  [pub_notes] NVARCHAR(512) NULL,
  [priv_created_on] DATETIMEOFFSET(7) DEFAULT (SYSDATETIMEOFFSET()) NOT NULL,
  [priv_modified_on] DATETIMEOFFSET(7) DEFAULT (SYSDATETIMEOFFSET()) NOT NULL
);
CREATE TABLE [etg].[urn_subdomains_entitlements] (
  [key_guid] UNIQUEIDENTIFIER NOT NULL,
  [ref_subdomain_guid] UNIQUEIDENTIFIER NOT NULL,
  [ref_entitlement_guid] UNIQUEIDENTIFIER NOT NULL,
  [ref_package_guid] UNIQUEIDENTIFIER NULL,
  [priv_created_on] DATETIMEOFFSET(7) DEFAULT (SYSDATETIMEOFFSET()) NOT NULL,
  [priv_modified_on] DATETIMEOFFSET(7) DEFAULT (SYSDATETIMEOFFSET()) NOT NULL
);
GO

-- primitives_types seed
INSERT INTO [etg].[primitives_types]
  (key_guid, ref_package_guid, pub_name, pub_mssql_sys_type, pub_odbc_type_code, pub_default_length, pub_emits_length, pub_mssql_type, pub_postgresql_type, pub_mysql_type, pub_python_type, pub_typescript_type, pub_json_type, pub_rust_type, pub_lua_type, pub_c_type, pub_cpp_stl_type, pub_cpp_win32_type, pub_notes)
VALUES
  ('81964F4E-C33C-50DC-9A51-13835213C765', 'F1954052-001D-5818-90DC-1953ADA7ABA1', 'JSON_DOC', NULL, -10, NULL, 0, 'NVARCHAR(MAX)', 'jsonb', 'json', 'dict', 'object', 'object', 'serde_json::Value', 'table', 'wchar_t*', 'std::wstring', 'LPWSTR', 'JSON document. MSSQL stores as NVARCHAR(MAX); Postgres uses native jsonb.'),
  ('5F1D4397-6FDF-501F-8200-2C80F842C226', 'F1954052-001D-5818-90DC-1953ADA7ABA1', 'STRING', 'nvarchar', -9, NULL, 1, 'NVARCHAR', 'varchar', 'varchar', 'str', 'string', 'string', 'String', 'string', 'wchar_t*', 'std::wstring', 'LPWSTR', 'Variable-length Unicode string. Column-level pub_max_length required.'),
  ('8B2B834A-DD93-5565-968B-31633778B165', 'F1954052-001D-5818-90DC-1953ADA7ABA1', 'INT64', 'bigint', -5, 8, 0, 'BIGINT', 'bigint', 'bigint', 'int', 'number', 'integer', 'i64', 'number', 'int64_t', 'int64_t', 'LONGLONG', '64-bit signed integer.'),
  ('FD5C4DAF-B409-5E29-AE77-3734196436C5', 'F1954052-001D-5818-90DC-1953ADA7ABA1', 'TEXT', NULL, -10, NULL, 0, 'NVARCHAR(MAX)', 'text', 'longtext', 'str', 'string', 'string', 'String', 'string', 'wchar_t*', 'std::wstring', 'LPWSTR', 'Unlimited-length Unicode text.'),
  ('6BDCE3EA-D6AE-51B6-A4A4-59C7DE62BB2E', 'F1954052-001D-5818-90DC-1953ADA7ABA1', 'FLOAT32', 'real', 7, 4, 0, 'REAL', 'real', 'float', 'float', 'number', 'number', 'f32', 'number', 'float', 'float', 'FLOAT', '32-bit IEEE 754 floating point. Sensor data, approximate values.'),
  ('9C42B636-AE44-5B34-BFAA-5D6C13E67C4E', 'F1954052-001D-5818-90DC-1953ADA7ABA1', 'VECTOR', 'vector', -10, NULL, 1, 'VECTOR', 'vector', 'vector', 'list[float]', 'number[]', 'array', 'Vec<f32>', '{number}', 'float*', 'std::vector<float>', 'FLOAT*', 'Vector embedding. Dimension count via pub_max_length. MSSQL/Azure SQL native; Postgres via pgvector; MySQL 9.0+ native.'),
  ('3B7630E9-FABA-5217-846C-65B1396362B3', 'F1954052-001D-5818-90DC-1953ADA7ABA1', 'INT16', 'smallint', 5, 2, 0, 'SMALLINT', 'smallint', 'smallint', 'int', 'number', 'integer', 'i16', 'number', 'int16_t', 'int16_t', 'SHORT', '16-bit signed integer (-32768 to 32767).'),
  ('B96704BE-0998-557F-BFEF-6A66BFA70FCD', 'F1954052-001D-5818-90DC-1953ADA7ABA1', 'FLOAT64', 'float', 6, 8, 0, 'FLOAT', 'double precision', 'double', 'float', 'number', 'number', 'f64', 'number', 'double', 'double', 'DOUBLE', '64-bit IEEE 754 floating point. Scientific computation, high-range approximation.'),
  ('57B18F56-18FF-5101-BF7D-766D14D1FFA4', 'F1954052-001D-5818-90DC-1953ADA7ABA1', 'DECIMAL_38_18', NULL, 3, NULL, 0, 'DECIMAL(38,18)', 'numeric(38,18)', 'decimal(38,18)', 'float', 'number', 'number', 'f64', 'number', 'double', 'double', 'DOUBLE', 'Maximum-precision decimal (38,18). Scientific computation, full-precision intermediates.'),
  ('E5B4B461-72DC-549F-9417-7ADC5F20A2B3', 'F1954052-001D-5818-90DC-1953ADA7ABA1', 'DECIMAL_28_12', NULL, 3, NULL, 0, 'DECIMAL(28,12)', 'numeric(28,12)', 'decimal(28,12)', 'float', 'number', 'number', 'f64', 'number', 'double', 'double', 'DOUBLE', 'High-precision decimal (28,12). Staging tables, pre-quantization.'),
  ('0F7B6061-E19F-54EC-8DB3-8913510B0331', 'F1954052-001D-5818-90DC-1953ADA7ABA1', 'BOOL', 'bit', -7, 1, 0, 'BIT', 'boolean', 'tinyint(1)', 'bool', 'boolean', 'boolean', 'bool', 'boolean', 'bool', 'bool', 'BOOL', 'Boolean flag.'),
  ('0DD1BC9C-1F1E-5EDD-99A8-99621EEB97B9', 'F1954052-001D-5818-90DC-1953ADA7ABA1', 'INT64_IDENTITY', NULL, -5, 8, 0, 'BIGINT IDENTITY(1,1)', 'bigserial', 'bigint auto_increment', 'int', 'number', 'integer', 'i64', 'number', 'int64_t', 'int64_t', 'LONGLONG', 'Auto-incrementing 64-bit integer. Identity is intrinsic to the type.'),
  ('908BC99F-0248-5B6D-ACE3-9EFC33179D58', 'F1954052-001D-5818-90DC-1953ADA7ABA1', 'DATE', 'date', 91, 3, 0, 'DATE', 'date', 'date', 'str', 'string', 'string', 'String', 'string', 'wchar_t*', 'std::wstring', 'LPWSTR', 'Date without time component.'),
  ('1BDC1401-59AB-5FE2-9611-A29BBADB5DFF', 'F1954052-001D-5818-90DC-1953ADA7ABA1', 'UUID', 'uniqueidentifier', -11, 16, 0, 'UNIQUEIDENTIFIER', 'uuid', 'char(36)', 'str', 'string', 'string', 'uuid::Uuid', 'string', 'uint8_t[16]', 'std::array<uint8_t,16>', 'GUID', '128-bit UUID / GUID.'),
  ('D76FBF83-480D-55D9-958A-C950E77B0C3C', 'F1954052-001D-5818-90DC-1953ADA7ABA1', 'INT8', 'tinyint', -6, 1, 0, 'TINYINT', 'smallint', 'tinyint unsigned', 'int', 'number', 'integer', 'u8', 'number', 'uint8_t', 'uint8_t', 'BYTE', '8-bit unsigned integer (0-255). Postgres lacks unsigned tinyint; uses smallint.'),
  ('D366E657-AEFC-58C6-B050-CABF89A24777', 'F1954052-001D-5818-90DC-1953ADA7ABA1', 'BINARY', NULL, -4, NULL, 0, 'VARBINARY(MAX)', 'bytea', 'longblob', 'bytes', 'Uint8Array', 'string', 'Vec<u8>', 'buffer', 'uint8_t*', 'std::vector<uint8_t>', 'LPBYTE', 'Variable-length binary data.'),
  ('404AEE90-D821-5C4E-93CB-DE83ACDA2E87', 'F1954052-001D-5818-90DC-1953ADA7ABA1', 'DECIMAL_19_5', NULL, 3, NULL, 0, 'DECIMAL(19,5)', 'decimal(19,5)', 'decimal(19,5)', 'float', 'number', 'number', 'f64', 'number', 'double', 'double', 'DOUBLE', 'Fixed-precision decimal (19,5). Financial: currency amounts, rates, unit prices.'),
  ('EFCACD96-7EDC-52FC-BFD7-F77A415E86BF', 'F1954052-001D-5818-90DC-1953ADA7ABA1', 'INT32', 'int', 4, 4, 0, 'INT', 'integer', 'int', 'int', 'number', 'integer', 'i32', 'number', 'int32_t', 'int32_t', 'LONG', '32-bit signed integer.'),
  ('A79CB6FE-3061-5BE6-BF2A-FCE975BBB45B', 'F1954052-001D-5818-90DC-1953ADA7ABA1', 'DATETIME_TZ', 'datetimeoffset', -155, NULL, 0, 'DATETIMEOFFSET(7)', 'timestamptz', 'datetime(6)', 'str', 'string', 'string', 'String', 'string', 'wchar_t*', 'std::wstring', 'LPWSTR', 'Timestamp with timezone offset. Platform standard for all timestamps.');

-- service_packages_manifest seed
INSERT INTO [dbo].[service_packages_manifest]
  (key_guid, ref_package_guid, pub_name, pub_version, pub_last_version, pub_is_sealed)
VALUES
  ('F1954052-001D-5818-90DC-1953ADA7ABA1', 'F1954052-001D-5818-90DC-1953ADA7ABA1', 'core', '0.3.8', NULL, 0),
  ('3051B31E-E885-52A0-A68A-2643EF82A8EC', '3051B31E-E885-52A0-A68A-2643EF82A8EC', 'setup', '0.3.8', NULL, 0),
  ('BF377AF7-BF95-5EE7-863D-84FA4669959B', 'BF377AF7-BF95-5EE7-863D-84FA4669959B', 'memory', '0.3.8', NULL, 0),
  ('7E203E54-5538-5C0F-B6E5-D276DCD04C36', '7E203E54-5538-5C0F-B6E5-D276DCD04C36', 'kernel', '0.3.8', NULL, 0),
  ('54401618-CC05-53F1-8EA4-F7B8B47A5B63', '54401618-CC05-53F1-8EA4-F7B8B47A5B63', 'reactapp', '0.3.7', NULL, 0);

-- primitives_enums_types seed
INSERT INTO [etg].[primitives_enums_types]
  (key_guid, ref_package_guid, pub_name, pub_notes)
VALUES
  ('8D45B743-0C9D-5DC9-9785-1E70DD0E2B33', '7E203E54-5538-5C0F-B6E5-D276DCD04C36', 'security_layer', 'Which of the three proofs a denial refused: IDENTITY (the claim), AUTHORIZATION (the operation), ACCESS (the transaction).'),
  ('C4A16972-FFE6-5B69-99C5-26929A4DDDD6', 'BF377AF7-BF95-5EE7-863D-84FA4669959B', 'memory_verdict', 'Why a dead end failed. NONE on every other kind.'),
  ('99CDECE4-EF53-51EE-8C89-296B2FEA29C9', '54401618-CC05-53F1-8EA4-F7B8B47A5B63', 'web_element_kind', 'What a web element is, and so what may be made of it.'),
  ('591FFB7D-AC6A-51B2-A9C4-3AF7F830B070', 'BF377AF7-BF95-5EE7-863D-84FA4669959B', 'memory_contradiction_state', 'The lifecycle of a contradiction.'),
  ('D5D948EC-D0E3-59B4-A5C1-3BEDE0043563', '7E203E54-5538-5C0F-B6E5-D276DCD04C36', 'host_status', 'Running-instance lifecycle of a service_hosts row: STARTING, SEALED, DRAINING, RELOADING, STOPPED.'),
  ('0FF0798B-8671-59AF-A994-3E669BC54869', 'BF377AF7-BF95-5EE7-863D-84FA4669959B', 'memory_maintenance_state', 'The lifecycle of a maintenance proposal.'),
  ('9F769339-D180-5A42-A266-3EAC88D82127', '7E203E54-5538-5C0F-B6E5-D276DCD04C36', 'http_method', 'The HTTP methods an address answers.'),
  ('2B810994-1AEE-535B-BDBF-3FEF06B3A199', 'BF377AF7-BF95-5EE7-863D-84FA4669959B', 'memory_document_role', 'What a document is to the entry it backs.'),
  ('2E459717-EAAD-5B83-B7A7-4A0294F416F3', '7E203E54-5538-5C0F-B6E5-D276DCD04C36', 'denial_reason', 'Why a layer refused. One row per refusal in system_security_denials.'),
  ('DAE27C16-E2D5-5E30-9E53-4A3D5126457B', 'BF377AF7-BF95-5EE7-863D-84FA4669959B', 'memory_maintenance_trigger', 'What raised a maintenance proposal.'),
  ('B8D346FC-02D6-54F6-8C31-4BACDB074217', '7E203E54-5538-5C0F-B6E5-D276DCD04C36', 'organization_kind', 'What an organization row is: the external thing it maps.'),
  ('9CF48D52-E482-5FF5-9D16-4DB0313E2CBE', '7E203E54-5538-5C0F-B6E5-D276DCD04C36', 'cloudhost_engine', 'The platform an entry point launches the process on.'),
  ('85D32E44-B86F-5C64-85A3-540826AEE9D9', '7E203E54-5538-5C0F-B6E5-D276DCD04C36', 'identity_provider', 'The provider that proved an identity: the issuer of a system_accounts_identities row.'),
  ('E3E7BEEC-9556-5AF6-847B-57AE69CA7FEB', '7E203E54-5538-5C0F-B6E5-D276DCD04C36', 'route_kind', 'How an address is registered on the server: ROUTE (a function answers a path), MOUNT (a file tree served under a path).'),
  ('15FD2285-6A25-50FA-BE42-59083593CE40', '7E203E54-5538-5C0F-B6E5-D276DCD04C36', 'module_role', 'MEP slot of a module: MANAGER (Operations, Maintenance), EXECUTOR (Execution, Management), PROVIDER, WORKER, SERVICE (the kernel services around the modules), PRIMITIVE (a standalone module with no executor). NULL on BaseModule, the base of every slot.'),
  ('D75EC1F3-8798-5F4C-9F23-590E743DD3BB', '7E203E54-5538-5C0F-B6E5-D276DCD04C36', 'sequence_kind', 'How a number sequence issues: STRICT (one number per call, gapless) or CACHED (pre-allocated block, unused remainder lost on restart).'),
  ('0C970E82-C74A-53FB-AA16-59C320800D4E', 'BF377AF7-BF95-5EE7-863D-84FA4669959B', 'memory_maintenance_kind', 'What a maintenance proposal asks for.'),
  ('A33B0A6C-B02E-548C-B809-5BCD66AD0CE2', '7E203E54-5538-5C0F-B6E5-D276DCD04C36', 'constraint_kind', 'Database constraint kinds: PRIMARY_KEY, FOREIGN_KEY, UNIQUE, CHECK.'),
  ('EF58FBC3-8CEB-58EB-B0B1-71754C3A35B4', 'BF377AF7-BF95-5EE7-863D-84FA4669959B', 'memory_contradiction_resolution', 'How a contradiction was settled. NONE while it is open.'),
  ('2273991E-F0E9-54CB-9AE9-774A381482FE', '7E203E54-5538-5C0F-B6E5-D276DCD04C36', 'security_channel', 'Where a unit of work entered the application: the channel provider that admitted it.'),
  ('723BE7C9-9D6F-51AD-AEEF-802EFC16891A', 'BF377AF7-BF95-5EE7-863D-84FA4669959B', 'memory_entry_kind', 'What an entry of the design record is.'),
  ('AD6207EF-CCF6-5291-B6A3-8FB49841B570', '7E203E54-5538-5C0F-B6E5-D276DCD04C36', 'task_status', 'Workflow instance lifecycle: PENDING, RUNNING, COMPLETE, FAILED, CANCELLING.'),
  ('0E58B357-7D1B-5F16-A73B-988D46753DCB', '7E203E54-5538-5C0F-B6E5-D276DCD04C36', 'task_disposition', 'Undo semantics of a workflow instance: REVERSIBLE, IRREVERSIBLE, TRANSIENT, CANCELLABLE. Orthogonal to retry.'),
  ('2ACA6AC0-35C0-5F49-99F7-9F7E7A3C6EC4', '7E203E54-5538-5C0F-B6E5-D276DCD04C36', 'audit_kind', 'Which change an audit tracking row records on a logged table.'),
  ('3E4DABC5-7E68-5992-9638-A048316D9B54', '7E203E54-5538-5C0F-B6E5-D276DCD04C36', 'ecosystem', 'The language or protocol a thing lives in: the type table''s target columns, then REACT, NODE and OAUTH.'),
  ('71E0A37D-5096-53C8-B277-A51504959A47', 'BF377AF7-BF95-5EE7-863D-84FA4669959B', 'memory_reference_kind', 'What a link says about the entry it points at. CONTAINS and NEXT are structure: they chain a document and count toward nothing.'),
  ('73B638C3-B0CC-55DE-B9D0-B6FA771ECEC3', 'BF377AF7-BF95-5EE7-863D-84FA4669959B', 'memory_document_fidelity', 'How a stored document compares with its source.'),
  ('6E90654C-7D82-5305-BA34-CBE14261C637', 'F1954052-001D-5818-90DC-1953ADA7ABA1', 'http_encoding', 'How an address reads its request and writes its answer.'),
  ('3EDDF305-E3A7-5BDB-B153-CEC42CE74704', 'BF377AF7-BF95-5EE7-863D-84FA4669959B', 'memory_entry_state', 'The lifecycle of an entry. Reads answer ACTIVE unless another is asked for.'),
  ('97FA3D3B-3F20-5C65-9945-CF441C14FB69', '7E203E54-5538-5C0F-B6E5-D276DCD04C36', 'schema_source', 'Origin of a generated schema view: PRIMARY (live introspection) or GENERATED (from db_* rows).'),
  ('B8367E90-DF76-5222-9BC3-CF7E60C271E9', '7E203E54-5538-5C0F-B6E5-D276DCD04C36', 'organization_role', 'What a member is in an organization: a MEMBER works in it, a MANAGER also decides who its members are.'),
  ('A5951A5C-5E34-543B-A431-D1FB7BEFE456', '7E203E54-5538-5C0F-B6E5-D276DCD04C36', 'route_mode', 'Which server answers an address: the application, or the setup utility that runs instead of it.'),
  ('E0BB24CE-6991-5312-9C6D-D54758C316F4', '7E203E54-5538-5C0F-B6E5-D276DCD04C36', 'module_dependency_kind', 'Kind of a module dependency edge: REQUIRES (get_module / constructor), INHERITS (base class).'),
  ('CCF63679-15F3-508A-BBDE-DB96A3AC8AEB', 'BF377AF7-BF95-5EE7-863D-84FA4669959B', 'memory_confidence_source', 'Where a confidence comes from.'),
  ('A45180DB-62E9-595D-ABD0-DF296D9CC302', '7E203E54-5538-5C0F-B6E5-D276DCD04C36', 'constraint_disposition', 'Referential action for FK constraints: NO_ACTION (engine default), CASCADE, SET_NULL, SET_DEFAULT.'),
  ('DF69A676-5444-5BE9-B1C6-F98BBCA89E96', '7E203E54-5538-5C0F-B6E5-D276DCD04C36', 'account_kind', 'What an account row is: INTERACTIVE (a person, first-seen by Auth), SYSTEM (application automation, sealed), SERVICE (infrastructure automation, unsealed), ANONYMOUS (the public grant: an account row, never a NULL).');

-- primitives_enums seed
INSERT INTO [etg].[primitives_enums]
  (key_guid, ref_enum_type_guid, ref_package_guid, pub_name, pub_value, pub_notes)
VALUES
  ('F4E51F94-B43A-5BBE-80A2-010170CB66EC', '3EDDF305-E3A7-5BDB-B153-CEC42CE74704', 'BF377AF7-BF95-5EE7-863D-84FA4669959B', 'ACTIVE', 1, 'Current.'),
  ('8D3A904D-81ED-5E70-B1B5-01DE623EA457', '723BE7C9-9D6F-51AD-AEEF-802EFC16891A', 'BF377AF7-BF95-5EE7-863D-84FA4669959B', 'SESSION_SUMMARY', 6, 'The resumable state of work in flight; links out, restates nothing.'),
  ('FE5F5F30-5818-5AC1-9117-02D9F3D7C60F', '3EDDF305-E3A7-5BDB-B153-CEC42CE74704', 'BF377AF7-BF95-5EE7-863D-84FA4669959B', 'LEGACY', 2, 'Over the size limit; waits to be split.'),
  ('8D351B62-4638-50A3-82C2-046CABD77423', '3E4DABC5-7E68-5992-9638-A048316D9B54', '7E203E54-5538-5C0F-B6E5-D276DCD04C36', 'CPP_WIN32', 11, 'C++ on Win32 (pub_cpp_win32_type).'),
  ('9BDF59A2-BDC9-51B1-937E-06674958C8C6', 'EF58FBC3-8CEB-58EB-B0B1-71754C3A35B4', 'BF377AF7-BF95-5EE7-863D-84FA4669959B', 'MISUNDERSTANDING', 6, 'They are about different things.'),
  ('2340DEE9-B623-5C88-8D24-08B0026C144F', '71E0A37D-5096-53C8-B277-A51504959A47', 'BF377AF7-BF95-5EE7-863D-84FA4669959B', 'DISAMBIGUATES', 5, 'Tells the two apart.'),
  ('776AFFA8-2800-5F7E-8CC6-09A527C88819', '723BE7C9-9D6F-51AD-AEEF-802EFC16891A', 'BF377AF7-BF95-5EE7-863D-84FA4669959B', 'DEADEND', 12, 'A fix loop: fixing A breaks B and fixing B breaks A.'),
  ('EF05FD3A-4BA9-5718-BE40-09B323BB6490', '15FD2285-6A25-50FA-BE42-59083593CE40', '7E203E54-5538-5C0F-B6E5-D276DCD04C36', 'PRIMITIVE', 5, 'Primitive slot: a standalone module with no executor that serves system or service data (configuration, enumerations, environment, logging); with MANAGER, the only role RPC may dispatch to.'),
  ('6B267D3E-BFF3-581A-A9F7-0B6FAE914D2F', '71E0A37D-5096-53C8-B277-A51504959A47', 'BF377AF7-BF95-5EE7-863D-84FA4669959B', 'NEXT', 10, 'A section and the one after it.'),
  ('9480AC47-B595-56BA-AD1D-0BE179EAC330', '15FD2285-6A25-50FA-BE42-59083593CE40', '7E203E54-5538-5C0F-B6E5-D276DCD04C36', 'PROVIDER', 2, 'Provider slot: the function interface to a primitive service, owned by an executor.'),
  ('9CEC3FED-3889-51C2-B923-0C3CEF3E9DEF', '723BE7C9-9D6F-51AD-AEEF-802EFC16891A', 'BF377AF7-BF95-5EE7-863D-84FA4669959B', 'INVARIANT', 3, 'What must always hold.'),
  ('5021699B-62F9-5CB5-8E27-0D44A5338FB9', 'B8D346FC-02D6-54F6-8C31-4BACDB074217', '7E203E54-5538-5C0F-B6E5-D276DCD04C36', 'SERVICE', 5, 'The organization that runs the service: the home of its automation accounts.'),
  ('C7438B20-8C36-555F-BA36-11680C631678', '0C970E82-C74A-53FB-AA16-59C320800D4E', 'BF377AF7-BF95-5EE7-863D-84FA4669959B', 'MISSING_DOCUMENT', 7, 'A source is named and not stored.'),
  ('9C308879-7205-5BA6-865F-13B0595C1B77', 'B8D346FC-02D6-54F6-8C31-4BACDB074217', '7E203E54-5538-5C0F-B6E5-D276DCD04C36', 'ENTRA_TENANT', 2, 'A Microsoft Entra tenant.'),
  ('A250ECDA-C756-5656-9D98-13E599CEEEF5', '591FFB7D-AC6A-51B2-A9C4-3AF7F830B070', 'BF377AF7-BF95-5EE7-863D-84FA4669959B', 'RESOLVED', 2, 'Settled.'),
  ('B1C2323E-BBE0-56A5-877B-148CB66FBA87', '2E459717-EAAD-5B83-B7A7-4A0294F416F3', '7E203E54-5538-5C0F-B6E5-D276DCD04C36', 'NO_CONTEXT', 4, 'A data request arrived with no security context.'),
  ('A3A294C6-66B6-5660-BC73-158A0CC1CE26', '0C970E82-C74A-53FB-AA16-59C320800D4E', 'BF377AF7-BF95-5EE7-863D-84FA4669959B', 'ORPHAN', 6, 'Nothing links to it.'),
  ('B49D3A49-4C7E-553D-845D-1659708FE398', '6E90654C-7D82-5305-BA34-CBE14261C637', 'F1954052-001D-5818-90DC-1953ADA7ABA1', 'QUERY', 1, 'Parameters in the query string.'),
  ('63B02AC6-5F36-576C-8FDD-16BFAC28EF3F', '0E58B357-7D1B-5F16-A73B-988D46753DCB', '7E203E54-5538-5C0F-B6E5-D276DCD04C36', 'REVERSIBLE', 0, 'Effect can be undone by a separately declared compensating task.'),
  ('455B666C-50F5-510C-AC28-1A0CD6E95ABB', '73B638C3-B0CC-55DE-B9D0-B6FA771ECEC3', 'BF377AF7-BF95-5EE7-863D-84FA4669959B', 'VERBATIM', 1, 'The same bytes.'),
  ('52826D8C-368B-54F5-83DD-21198CB1443D', '0FF0798B-8671-59AF-A994-3E669BC54869', 'BF377AF7-BF95-5EE7-863D-84FA4669959B', 'EXPIRED', 4, 'No longer applies.'),
  ('42F94FF8-13E3-516F-AF51-248652154F56', '6E90654C-7D82-5305-BA34-CBE14261C637', 'F1954052-001D-5818-90DC-1953ADA7ABA1', 'PAGE', 4, 'An answer for a browser: a redirect when the result names one, else a page.'),
  ('0CFC693C-C427-5DA1-8A03-24D52A8BCA7D', 'D75EC1F3-8798-5F4C-9F23-590E743DD3BB', '7E203E54-5538-5C0F-B6E5-D276DCD04C36', 'STRICT', 0, 'One number per call, issued and audited in one transaction; no gaps at issue.'),
  ('7B40E74E-BCDD-561C-9961-254359AE11E7', '85D32E44-B86F-5C64-85A3-540826AEE9D9', '7E203E54-5538-5C0F-B6E5-D276DCD04C36', 'ENTRA', 5, 'A Microsoft Entra work or school account: the subject is the object id, the tenant is the directory.'),
  ('C267B066-0A7F-52EB-9DE0-283A322BD2FB', '15FD2285-6A25-50FA-BE42-59083593CE40', '7E203E54-5538-5C0F-B6E5-D276DCD04C36', 'WORKER', 3, 'Worker slot: runs on its own cadence (start / stop), owned by a provider.'),
  ('631D5075-AB64-5BE6-B945-288CEF4B728F', '9F769339-D180-5A42-A266-3EAC88D82127', '7E203E54-5538-5C0F-B6E5-D276DCD04C36', 'GET', 1, 'HTTP GET.'),
  ('E6DA0CC9-161A-5975-AABF-2B55713D13A1', '0E58B357-7D1B-5F16-A73B-988D46753DCB', '7E203E54-5538-5C0F-B6E5-D276DCD04C36', 'TRANSIENT', 2, 'No persistent effect; safe to discard mid-execution.'),
  ('E338CDDA-D65F-51C6-AABD-2B6295480902', '6E90654C-7D82-5305-BA34-CBE14261C637', 'F1954052-001D-5818-90DC-1953ADA7ABA1', 'COOKIE', 6, 'The browser''s own addresses: a JSON body, and its refresh and start tokens read from and written to their cookies, never the body.'),
  ('6DC19F2B-5556-5A2C-81A0-2C81C253F004', '2273991E-F0E9-54CB-9AE9-774A381482FE', '7E203E54-5538-5C0F-B6E5-D276DCD04C36', 'KERNEL', 7, 'The kernel bootstrap before core is up.'),
  ('69987577-881F-5774-8A34-2C992C101044', '9F769339-D180-5A42-A266-3EAC88D82127', '7E203E54-5538-5C0F-B6E5-D276DCD04C36', 'POST', 2, 'HTTP POST.'),
  ('76817AC2-CDA4-5E24-9D0C-2DE45BC423D6', '6E90654C-7D82-5305-BA34-CBE14261C637', 'F1954052-001D-5818-90DC-1953ADA7ABA1', 'JSON', 3, 'A JSON document: the request''s body, or the bare result.'),
  ('7E48A103-DB8B-590B-BB2F-308E5A000837', 'AD6207EF-CCF6-5291-B6A3-8FB49841B570', '7E203E54-5538-5C0F-B6E5-D276DCD04C36', 'CANCELLING', 4, 'Cancellation requested. The worker aborts and transitions to FAILED or COMPLETE.'),
  ('8198E72D-F2F0-53EC-BFA4-320083844D9C', 'D5D948EC-D0E3-59B4-A5C1-3BEDE0043563', '7E203E54-5538-5C0F-B6E5-D276DCD04C36', 'RELOADING', 3, 'Written by the workflow side onto a sealed host; the host observes it, drains and exits, and the host runtime restarts it.'),
  ('7F5A9420-2079-511F-A3AE-32FB5C6F3EBA', 'DAE27C16-E2D5-5E30-9E53-4A3D5126457B', 'BF377AF7-BF95-5EE7-863D-84FA4669959B', 'VALIDATE', 4, 'The maintenance pass.'),
  ('0742F983-E3AB-513E-A0B7-347D9FAFF62A', 'D5D948EC-D0E3-59B4-A5C1-3BEDE0043563', '7E203E54-5538-5C0F-B6E5-D276DCD04C36', 'DRAINING', 2, 'The kernel is draining: modules stop accepting work ahead of shutdown.'),
  ('C7486C52-EE25-5AB0-AD7A-34CB3A87D46D', 'D5D948EC-D0E3-59B4-A5C1-3BEDE0043563', '7E203E54-5538-5C0F-B6E5-D276DCD04C36', 'SEALED', 1, 'Every module has sealed; the host is live. The only state reload() moves to RELOADING.'),
  ('1E73E0C6-715A-5058-9AA6-3504D2C7EF4F', '723BE7C9-9D6F-51AD-AEEF-802EFC16891A', 'BF377AF7-BF95-5EE7-863D-84FA4669959B', 'ROLLBACK', 13, 'A changeset that was not taken; no verdict on the work, never a dead end.'),
  ('18634892-09D0-5F77-98B9-364EB817C4E5', '3E4DABC5-7E68-5992-9638-A048316D9B54', '7E203E54-5538-5C0F-B6E5-D276DCD04C36', 'POSTGRESQL', 2, 'PostgreSQL (pub_postgresql_type).'),
  ('98CD4D02-C6AE-51A8-8386-3A7C8B8E5845', '3EDDF305-E3A7-5BDB-B153-CEC42CE74704', 'BF377AF7-BF95-5EE7-863D-84FA4669959B', 'DRAFT', 5, 'Not settled; an open conflict.'),
  ('D85A8442-FE0A-5465-AE4D-3D8661D88C10', 'EF58FBC3-8CEB-58EB-B0B1-71754C3A35B4', 'BF377AF7-BF95-5EE7-863D-84FA4669959B', 'TYPO', 4, 'The second claim is malformed.'),
  ('D659CC49-0073-55F5-9E52-3DD0C17D9452', '723BE7C9-9D6F-51AD-AEEF-802EFC16891A', 'BF377AF7-BF95-5EE7-863D-84FA4669959B', 'DECISION', 2, 'A choice that was made, and why.'),
  ('7E4B52E6-99E9-5D25-A2F4-3EBCCC0EF5F3', '723BE7C9-9D6F-51AD-AEEF-802EFC16891A', 'BF377AF7-BF95-5EE7-863D-84FA4669959B', 'INCIDENT', 9, 'One observed event: a violation, a correction.'),
  ('0463ADA9-C525-5B0B-A672-3FBC6E43ACCD', 'A45180DB-62E9-595D-ABD0-DF296D9CC302', '7E203E54-5538-5C0F-B6E5-D276DCD04C36', 'SET_NULL', 2, 'Child FK columns set to NULL on parent delete/update. Child column must be nullable.'),
  ('95DACEEB-34CC-54C6-82CB-3FD45AEF5B2D', 'AD6207EF-CCF6-5291-B6A3-8FB49841B570', '7E203E54-5538-5C0F-B6E5-D276DCD04C36', 'FAILED', 3, 'Execution failed; pub_error holds the detail. Re-declaration flips it back to PENDING when attempts remain.'),
  ('B70AAD7B-2510-503D-8E00-4257AC7FD413', '3EDDF305-E3A7-5BDB-B153-CEC42CE74704', 'BF377AF7-BF95-5EE7-863D-84FA4669959B', 'CONFLICT', 8, 'Contradicted, not resolved.'),
  ('A53AD8E2-5001-5410-A0ED-426942736B00', '0FF0798B-8671-59AF-A994-3E669BC54869', 'BF377AF7-BF95-5EE7-863D-84FA4669959B', 'APPLIED', 2, 'Accepted.'),
  ('CDD869D4-250D-5E31-BA98-442C25942C03', '723BE7C9-9D6F-51AD-AEEF-802EFC16891A', 'BF377AF7-BF95-5EE7-863D-84FA4669959B', 'SNIPPET', 7, 'A piece of code worth keeping.'),
  ('C209D790-FC6C-5EA5-873B-4439E1641AF4', '73B638C3-B0CC-55DE-B9D0-B6FA771ECEC3', 'BF377AF7-BF95-5EE7-863D-84FA4669959B', 'UNRECOVERED', 3, 'Known, not obtained.'),
  ('25CAB491-0ACC-54CC-BAE0-46ADF0038079', 'A5951A5C-5E34-543B-A431-D1FB7BEFE456', '7E203E54-5538-5C0F-B6E5-D276DCD04C36', 'SETUP', 2, 'The setup utility, while SETUP_ENABLED is on. It binds its own; the row describes it.'),
  ('DA94E120-6D8C-5604-914F-46D30FA08FFD', 'DAE27C16-E2D5-5E30-9E53-4A3D5126457B', 'BF377AF7-BF95-5EE7-863D-84FA4669959B', 'LINK', 3, 'A link.'),
  ('2DEA4791-F676-52A4-8D45-46F520B0985C', '2273991E-F0E9-54CB-9AE9-774A381482FE', '7E203E54-5538-5C0F-B6E5-D276DCD04C36', 'SCHEDULER', 5, 'A scheduled task.'),
  ('55C4FCDF-AEE2-539A-A909-472848A9C183', '0E58B357-7D1B-5F16-A73B-988D46753DCB', '7E203E54-5538-5C0F-B6E5-D276DCD04C36', 'IRREVERSIBLE', 1, 'Effect cannot be undone through the system; external recovery only.'),
  ('5D63A618-A1F3-5226-A6C8-4795E3395276', 'DF69A676-5444-5BE9-B1C6-F98BBCA89E96', '7E203E54-5538-5C0F-B6E5-D276DCD04C36', 'INTERACTIVE', 1, 'A person; the only kind Auth will log in.'),
  ('EE944EBC-A540-59B5-8FE7-4A0EB289733E', 'C4A16972-FFE6-5B69-99C5-26929A4DDDD6', 'BF377AF7-BF95-5EE7-863D-84FA4669959B', 'CONDITIONAL', 3, 'It failed on a named condition that may lift.'),
  ('804DA514-F6E6-564C-9C43-4A57D9A9D8EC', '2273991E-F0E9-54CB-9AE9-774A381482FE', '7E203E54-5538-5C0F-B6E5-D276DCD04C36', 'MCP', 2, 'The MCP gateway.'),
  ('929319D1-3FA4-5718-83CA-4AC2458DA7AD', '9CF48D52-E482-5FF5-9D16-4DB0313E2CBE', '7E203E54-5538-5C0F-B6E5-D276DCD04C36', 'AKS', 4, 'Azure Kubernetes Service.'),
  ('9709309C-F309-54C0-BE4E-4B40D561154A', 'D5D948EC-D0E3-59B4-A5C1-3BEDE0043563', '7E203E54-5538-5C0F-B6E5-D276DCD04C36', 'STOPPED', 4, 'The kernel stopped, or the stale sweep found the heartbeat older than the grace period. Terminal.'),
  ('862F7F38-9A75-5303-B0F4-4BE31DB06074', '0E58B357-7D1B-5F16-A73B-988D46753DCB', '7E203E54-5538-5C0F-B6E5-D276DCD04C36', 'CANCELLABLE', 3, 'May be cancelled before or during execution without a compensating task.'),
  ('711D8B7A-C4DF-5B0B-95DF-4E401956C893', '2273991E-F0E9-54CB-9AE9-774A381482FE', '7E203E54-5538-5C0F-B6E5-D276DCD04C36', 'DISCORD', 3, 'The Discord gateway.'),
  ('0B8D7AEF-E7C2-581C-9E93-4E77D31D12E6', 'A45180DB-62E9-595D-ABD0-DF296D9CC302', '7E203E54-5538-5C0F-B6E5-D276DCD04C36', 'NO_ACTION', 0, 'Engine default. No clause emitted.'),
  ('07F7A4C6-F4A1-5015-922F-4EB638A17EBB', '85D32E44-B86F-5C64-85A3-540826AEE9D9', '7E203E54-5538-5C0F-B6E5-D276DCD04C36', 'DISCORD', 3, 'A Discord account.'),
  ('A430017A-CC6E-50E6-B160-4EB80669E26E', '2E459717-EAAD-5B83-B7A7-4A0294F416F3', '7E203E54-5538-5C0F-B6E5-D276DCD04C36', 'UNKNOWN_TERM', 2, 'A namespace, domain, subdomain or function term is not registered.'),
  ('D9B2D21D-B517-57CD-9751-4FFB4E9359AC', '3E4DABC5-7E68-5992-9638-A048316D9B54', '7E203E54-5538-5C0F-B6E5-D276DCD04C36', 'TYPESCRIPT', 5, 'TypeScript (pub_typescript_type).'),
  ('6738B3A9-D896-5787-8C57-50427F9DDC1A', '591FFB7D-AC6A-51B2-A9C4-3AF7F830B070', 'BF377AF7-BF95-5EE7-863D-84FA4669959B', 'OPEN', 1, 'Waits for a person.'),
  ('A360C102-6EA8-545A-88BB-56745C628EFE', 'EF58FBC3-8CEB-58EB-B0B1-71754C3A35B4', 'BF377AF7-BF95-5EE7-863D-84FA4669959B', 'NONE', 1, 'Not settled.'),
  ('DCCDD165-3A72-558F-BA6C-571F50566EA6', 'B8367E90-DF76-5222-9BC3-CF7E60C271E9', '7E203E54-5538-5C0F-B6E5-D276DCD04C36', 'MANAGER', 2, 'Works in the organization and manages its members.'),
  ('61CD3B33-7F7C-55DA-9E69-57BC83C4634F', '723BE7C9-9D6F-51AD-AEEF-802EFC16891A', 'BF377AF7-BF95-5EE7-863D-84FA4669959B', 'SPEC', 4, 'How a part is designed.'),
  ('FCB12AB2-4247-5AF8-BE5E-5A3CF9D81024', 'B8D346FC-02D6-54F6-8C31-4BACDB074217', '7E203E54-5538-5C0F-B6E5-D276DCD04C36', 'DISCORD_GUILD', 1, 'A Discord server.'),
  ('0F4BF127-54A0-5399-9E0E-5B96ED9F6A74', '6E90654C-7D82-5305-BA34-CBE14261C637', 'F1954052-001D-5818-90DC-1953ADA7ABA1', 'FORM', 2, 'Parameters in a form-encoded body.'),
  ('832560FD-94D6-5DB1-840C-5F99E84A76B3', '6E90654C-7D82-5305-BA34-CBE14261C637', 'F1954052-001D-5818-90DC-1953ADA7ABA1', 'FILE', 5, 'A file from a tree the server mounts.'),
  ('91BEBF86-52C3-52ED-A898-5FEF46FC42DC', '0C970E82-C74A-53FB-AA16-59C320800D4E', 'BF377AF7-BF95-5EE7-863D-84FA4669959B', 'DECOMPOSE', 1, 'Split an entry that is too large.'),
  ('F27A1490-C836-5133-91F6-613E5AFA377B', 'CCF63679-15F3-508A-BBDE-DB96A3AC8AEB', 'BF377AF7-BF95-5EE7-863D-84FA4669959B', 'AGENT', 1, 'The agent''s own.'),
  ('1969886F-714B-5614-AEB0-61CC43997B1C', '15FD2285-6A25-50FA-BE42-59083593CE40', '7E203E54-5538-5C0F-B6E5-D276DCD04C36', 'EXECUTOR', 1, 'Executor slot: dispatch behind a manager (Execution, Management).'),
  ('61BC9CBF-D859-5273-97CC-620E3EA92CD1', '2B810994-1AEE-535B-BDBF-3FEF06B3A199', 'BF377AF7-BF95-5EE7-863D-84FA4669959B', 'SUPPORTING', 2, 'One source among others.'),
  ('84142A8E-B73F-5746-B71F-62C1990752BB', 'A45180DB-62E9-595D-ABD0-DF296D9CC302', '7E203E54-5538-5C0F-B6E5-D276DCD04C36', 'CASCADE', 1, 'Delete or update of parent triggers same operation on children.'),
  ('E199221C-5AAF-5C63-A794-64BD70980529', 'EF58FBC3-8CEB-58EB-B0B1-71754C3A35B4', 'BF377AF7-BF95-5EE7-863D-84FA4669959B', 'CONTRADICTION', 5, 'Both stand.'),
  ('84917A69-DB76-5621-8678-66A21A8783AD', '97FA3D3B-3F20-5C65-9945-CF441C14FB69', '7E203E54-5538-5C0F-B6E5-D276DCD04C36', 'GENERATED', 1, 'Declared schema generated from db_* rows.'),
  ('D99FF369-4BA3-5755-875B-68DC44FDCE81', '2ACA6AC0-35C0-5F49-99F7-9F7E7A3C6EC4', '7E203E54-5538-5C0F-B6E5-D276DCD04C36', 'INSERT', 1, 'A record was created.'),
  ('16989734-B8ED-565F-83FC-6A3D75409C83', '3E4DABC5-7E68-5992-9638-A048316D9B54', '7E203E54-5538-5C0F-B6E5-D276DCD04C36', 'MYSQL', 3, 'MySQL (pub_mysql_type).'),
  ('DA68653F-92E8-5128-9FD7-6AE511E89CFD', 'AD6207EF-CCF6-5291-B6A3-8FB49841B570', '7E203E54-5538-5C0F-B6E5-D276DCD04C36', 'RUNNING', 1, 'Claimed and executing. Stale-claim recovery returns an abandoned RUNNING row to PENDING and counts the attempt.'),
  ('1F842470-7BFB-5B52-9A23-6DAB5D6A6D21', '3EDDF305-E3A7-5BDB-B153-CEC42CE74704', 'BF377AF7-BF95-5EE7-863D-84FA4669959B', 'HISTORICAL', 7, 'Was true at its time.'),
  ('C546499A-0884-57F0-A3FC-6E0223699790', '3E4DABC5-7E68-5992-9638-A048316D9B54', '7E203E54-5538-5C0F-B6E5-D276DCD04C36', 'LUA', 8, 'Lua (pub_lua_type).'),
  ('8A147BC7-1452-537B-AB9D-74BB152E6FA4', '8D45B743-0C9D-5DC9-9785-1E70DD0E2B33', '7E203E54-5538-5C0F-B6E5-D276DCD04C36', 'AUTHORIZATION', 2, 'RPC dispatch refused the operation.'),
  ('7A96D636-8D6C-5928-9B96-74D9867F863C', '2ACA6AC0-35C0-5F49-99F7-9F7E7A3C6EC4', '7E203E54-5538-5C0F-B6E5-D276DCD04C36', 'UPDATE', 2, 'A record was changed.'),
  ('5D015CC3-DB37-5A02-BC56-75383E80924A', '15FD2285-6A25-50FA-BE42-59083593CE40', '7E203E54-5538-5C0F-B6E5-D276DCD04C36', 'SERVICE', 4, 'Service slot: a kernel service that exists before and around the modules (LifecycleManager, ModuleManager). Listed and mapped, never loaded as a module.'),
  ('D8099D4C-D0E5-53CB-B7F9-75553C47BBBD', '9CF48D52-E482-5FF5-9D16-4DB0313E2CBE', '7E203E54-5538-5C0F-B6E5-D276DCD04C36', 'LOCAL', 1, 'A developer machine: dev.sh / dev.cmd, uvicorn with reload on localhost.'),
  ('A55B89BC-118F-5ECF-A20A-7650473D48B4', 'A5951A5C-5E34-543B-A431-D1FB7BEFE456', '7E203E54-5538-5C0F-B6E5-D276DCD04C36', 'LIVE', 1, 'The application, bound from the rows by the gateway.'),
  ('A234CD1E-E204-5156-A3C4-768CA2627465', 'CCF63679-15F3-508A-BBDE-DB96A3AC8AEB', 'BF377AF7-BF95-5EE7-863D-84FA4669959B', 'IMPORTED', 4, 'Taken over from a document.'),
  ('F1588D29-729A-5DD3-ABDB-799CC3C6EE51', '2E459717-EAAD-5B83-B7A7-4A0294F416F3', 'F1954052-001D-5818-90DC-1953ADA7ABA1', 'INVALID_CLIENT', 9, 'The OAuth client is not registered, or is revoked.'),
  ('C265713B-8C09-58AB-954D-7B9D795841A6', '3E4DABC5-7E68-5992-9638-A048316D9B54', '7E203E54-5538-5C0F-B6E5-D276DCD04C36', 'JSON', 6, 'JSON (pub_json_type).'),
  ('7A65F809-ACD3-5067-99CE-8034462AAE3A', '2E459717-EAAD-5B83-B7A7-4A0294F416F3', '7E203E54-5538-5C0F-B6E5-D276DCD04C36', 'NO_GRANT', 3, 'The decoration holds no role or entitlement the term requires.'),
  ('0561BDED-2B3A-5254-BD8E-81F7A6775DB3', '3EDDF305-E3A7-5BDB-B153-CEC42CE74704', 'BF377AF7-BF95-5EE7-863D-84FA4669959B', 'SUPERSEDED', 3, 'Replaced by another entry.'),
  ('7B4D144C-87AA-5313-AEAF-84B51E257121', '2273991E-F0E9-54CB-9AE9-774A381482FE', '7E203E54-5538-5C0F-B6E5-D276DCD04C36', 'SETUP', 6, 'Setup mode or an installer script.'),
  ('9B2C7A35-44DC-5479-84AA-853C004633C9', '97FA3D3B-3F20-5C65-9945-CF441C14FB69', '7E203E54-5538-5C0F-B6E5-D276DCD04C36', 'PRIMARY', 0, 'Live database schema introspected via the engine catalog (sys.* / INFORMATION_SCHEMA).'),
  ('B5ACACE3-9672-5E87-8B25-87460C046A6E', '0FF0798B-8671-59AF-A994-3E669BC54869', 'BF377AF7-BF95-5EE7-863D-84FA4669959B', 'PENDING', 1, 'Waits for a decision.'),
  ('8F4805BE-E171-5746-AE8C-8AC27B87072D', 'C4A16972-FFE6-5B69-99C5-26929A4DDDD6', 'BF377AF7-BF95-5EE7-863D-84FA4669959B', 'NONE', 1, 'Not a dead end.'),
  ('23FD392F-3E87-5503-ADAF-8D5E787264CF', 'C4A16972-FFE6-5B69-99C5-26929A4DDDD6', 'BF377AF7-BF95-5EE7-863D-84FA4669959B', 'FUNDAMENTAL', 2, 'The approach cannot work.'),
  ('E6082F0F-DE45-5028-B943-8DCC083EC6E0', '71E0A37D-5096-53C8-B277-A51504959A47', 'BF377AF7-BF95-5EE7-863D-84FA4669959B', 'CITES', 1, 'Refers to it.'),
  ('241ED865-08A6-5033-BDC5-8E232DD5825C', '0C970E82-C74A-53FB-AA16-59C320800D4E', 'BF377AF7-BF95-5EE7-863D-84FA4669959B', 'DEDUP', 2, 'Two entries say the same.'),
  ('A43D074B-DB18-5953-8B33-8E8F19445854', '71E0A37D-5096-53C8-B277-A51504959A47', 'BF377AF7-BF95-5EE7-863D-84FA4669959B', 'CONTAINS', 9, 'A document and its section.'),
  ('24851DFB-9087-5CC5-B54E-9035787A5DE3', 'B8D346FC-02D6-54F6-8C31-4BACDB074217', '7E203E54-5538-5C0F-B6E5-D276DCD04C36', 'GAME_GUILD', 3, 'An in-game guild.'),
  ('DE05100F-5B9E-5BC2-958E-90DB68105DA5', '3E4DABC5-7E68-5992-9638-A048316D9B54', '7E203E54-5538-5C0F-B6E5-D276DCD04C36', 'OAUTH', 14, 'An address the OAuth protocol fixes.'),
  ('7DE9090C-A9B6-5AF4-968B-90E2A74D61A3', 'DAE27C16-E2D5-5E30-9E53-4A3D5126457B', 'BF377AF7-BF95-5EE7-863D-84FA4669959B', 'WRITE', 2, 'A write.'),
  ('ECC93919-E233-5E60-BD5B-933BA19F420E', 'EF58FBC3-8CEB-58EB-B0B1-71754C3A35B4', 'BF377AF7-BF95-5EE7-863D-84FA4669959B', 'CORRECTION', 2, 'The first claim was wrong.'),
  ('EE2AABCE-FA0A-53FD-BE39-93B7F766CB1C', '3E4DABC5-7E68-5992-9638-A048316D9B54', '7E203E54-5538-5C0F-B6E5-D276DCD04C36', 'MSSQL', 1, 'Microsoft SQL Server (pub_mssql_type).'),
  ('7BEB7DFF-B25E-5437-B9D3-94FE6243812F', 'A33B0A6C-B02E-548C-B809-5BCD66AD0CE2', '7E203E54-5538-5C0F-B6E5-D276DCD04C36', 'UNIQUE', 2, 'Unique constraint. Columns via constraint_columns junction.'),
  ('DD1A52E9-2406-5685-8DAE-979800421E30', '3EDDF305-E3A7-5BDB-B153-CEC42CE74704', 'BF377AF7-BF95-5EE7-863D-84FA4669959B', 'ARCHIVED', 4, 'Kept, out of use.'),
  ('588485C8-4B0E-590D-8CE1-97985F6C7A21', '3E4DABC5-7E68-5992-9638-A048316D9B54', '7E203E54-5538-5C0F-B6E5-D276DCD04C36', 'NODE', 13, 'Node.'),
  ('E43C620F-A5E6-50A0-B308-97AB14BB653C', '2ACA6AC0-35C0-5F49-99F7-9F7E7A3C6EC4', '7E203E54-5538-5C0F-B6E5-D276DCD04C36', 'DELETE', 3, 'A record was removed.'),
  ('BF2737A1-C020-577E-8503-98C292960B5C', 'D5D948EC-D0E3-59B4-A5C1-3BEDE0043563', '7E203E54-5538-5C0F-B6E5-D276DCD04C36', 'STARTING', 0, 'Registered at kernel startup; the application is not yet sealed.'),
  ('E36638C7-E747-5252-BBB0-98F853435209', '8D45B743-0C9D-5DC9-9785-1E70DD0E2B33', '7E203E54-5538-5C0F-B6E5-D276DCD04C36', 'ACCESS', 3, 'The data layer refused the transaction.'),
  ('2DE32494-7088-50FC-9110-990902AE176D', 'B8D346FC-02D6-54F6-8C31-4BACDB074217', '7E203E54-5538-5C0F-B6E5-D276DCD04C36', 'PERSONAL', 4, 'One account''s own organization: every account has one, and it is that account''s home.'),
  ('EABD3F91-B914-5C42-B2B5-99ECB6692F33', 'EF58FBC3-8CEB-58EB-B0B1-71754C3A35B4', 'BF377AF7-BF95-5EE7-863D-84FA4669959B', 'NEW_VERSION', 3, 'Both were true, at different times.'),
  ('ED427686-BB03-5DF5-A91B-9A7995C50748', '2ACA6AC0-35C0-5F49-99F7-9F7E7A3C6EC4', '7E203E54-5538-5C0F-B6E5-D276DCD04C36', 'READ', 4, 'A record was read.'),
  ('418D6F77-46B6-584B-90C9-9B64B2E8B2AB', '2E459717-EAAD-5B83-B7A7-4A0294F416F3', 'F1954052-001D-5818-90DC-1953ADA7ABA1', 'INVALID_GRANT', 10, 'An authorization code or a refresh token does not prove, or is spent.'),
  ('B4D4A40E-3B0D-54DB-9191-9BE1C83428DC', '723BE7C9-9D6F-51AD-AEEF-802EFC16891A', 'BF377AF7-BF95-5EE7-863D-84FA4669959B', 'RULE', 1, 'A constraint on how code is written.'),
  ('4733EB2A-A19B-5BDD-860B-9C1DE964DAE1', 'DF69A676-5444-5BE9-B1C6-F98BBCA89E96', '7E203E54-5538-5C0F-B6E5-D276DCD04C36', 'SERVICE', 3, 'The service automation account: infrastructure work, unsealed.'),
  ('7622B404-9CD6-5CE0-99D5-A0FC26491C49', '85D32E44-B86F-5C64-85A3-540826AEE9D9', '7E203E54-5538-5C0F-B6E5-D276DCD04C36', 'GOOGLE', 2, 'A Google account.'),
  ('3A91667B-AC19-53D9-8666-A1538025D0AB', '2E459717-EAAD-5B83-B7A7-4A0294F416F3', '7E203E54-5538-5C0F-B6E5-D276DCD04C36', 'NO_IDENTITY', 1, 'No usable bearer: malformed, expired or unsigned.'),
  ('5743BD09-4619-5DD4-BA72-A2275724D9C5', 'B8367E90-DF76-5222-9BC3-CF7E60C271E9', '7E203E54-5538-5C0F-B6E5-D276DCD04C36', 'MEMBER', 1, 'Works in the organization.'),
  ('DE97CCBB-2833-577C-AFB1-A4588E791766', 'E3E7BEEC-9556-5AF6-847B-57AE69CA7FEB', '7E203E54-5538-5C0F-B6E5-D276DCD04C36', 'MOUNT', 2, 'A file tree is served under a path.'),
  ('6624B465-211B-56C1-8836-A6A8A0CE3709', '9CF48D52-E482-5FF5-9D16-4DB0313E2CBE', '7E203E54-5538-5C0F-B6E5-D276DCD04C36', 'ACA', 3, 'Azure Container Apps.'),
  ('6643BCB1-6D70-5214-BB55-A79985C89FC6', 'AD6207EF-CCF6-5291-B6A3-8FB49841B570', '7E203E54-5538-5C0F-B6E5-D276DCD04C36', 'PENDING', 0, 'Declared, awaiting claim by the workflow worker.'),
  ('A8932857-D1E5-5035-B255-A916057CCBB6', 'CCF63679-15F3-508A-BBDE-DB96A3AC8AEB', 'BF377AF7-BF95-5EE7-863D-84FA4669959B', 'DERIVED', 3, 'Worked out from other entries.'),
  ('05400660-7856-5AA1-B5A6-A977E16472F7', '3E4DABC5-7E68-5992-9638-A048316D9B54', '7E203E54-5538-5C0F-B6E5-D276DCD04C36', 'C', 9, 'C (pub_c_type).'),
  ('FF2B001A-6CDF-509C-92FD-A9D0B1EFA852', '723BE7C9-9D6F-51AD-AEEF-802EFC16891A', 'BF377AF7-BF95-5EE7-863D-84FA4669959B', 'NOTE', 5, 'An observation or a finding.'),
  ('D8A3842E-CB0A-51CF-A5AC-AD170B099068', '3EDDF305-E3A7-5BDB-B153-CEC42CE74704', 'BF377AF7-BF95-5EE7-863D-84FA4669959B', 'RETIRED', 6, 'Withdrawn.'),
  ('54521805-900E-549B-A88A-B00F3228E61F', '71E0A37D-5096-53C8-B277-A51504959A47', 'BF377AF7-BF95-5EE7-863D-84FA4669959B', 'ATTEMPTED_FOR', 8, 'A dead end, and the problem it attacked.'),
  ('FECC308E-7175-537C-9779-B1EF64C76306', '2E459717-EAAD-5B83-B7A7-4A0294F416F3', '7E203E54-5538-5C0F-B6E5-D276DCD04C36', 'DISABLED_ACCOUNT', 7, 'The account is disabled.'),
  ('7BE1B475-68D8-5A09-AA14-B3BC20F15040', 'A45180DB-62E9-595D-ABD0-DF296D9CC302', '7E203E54-5538-5C0F-B6E5-D276DCD04C36', 'SET_DEFAULT', 3, 'Child FK columns set to their column DEFAULT on parent delete/update.'),
  ('28954C5B-62EB-5540-B9F3-B7FD3A620D2B', '71E0A37D-5096-53C8-B277-A51504959A47', 'BF377AF7-BF95-5EE7-863D-84FA4669959B', 'SUPPORTS', 2, 'Reinforces it.'),
  ('BC044A8D-0DF0-5C44-A1D3-B98A77A3DD0D', '99CDECE4-EF53-51EE-8C89-296B2FEA29C9', '54401618-CC05-53F1-8EA4-F7B8B47A5B63', 'COMPONENT', 2, 'A tree of its own that a node places as one element, given its properties. Never sent to the client.'),
  ('CBBE4BAA-C01E-51AA-9AE7-BAD80BE54A0E', '723BE7C9-9D6F-51AD-AEEF-802EFC16891A', 'BF377AF7-BF95-5EE7-863D-84FA4669959B', 'CONCEPT', 10, 'A direction, not ruled.'),
  ('902AD192-A7F8-5C81-8E7D-BCCCC315B2AA', '0C970E82-C74A-53FB-AA16-59C320800D4E', 'BF377AF7-BF95-5EE7-863D-84FA4669959B', 'MERGE', 4, 'Fold entries into one.'),
  ('DACBAA7E-4F4E-5861-8386-C041B8BDE309', 'AD6207EF-CCF6-5291-B6A3-8FB49841B570', '7E203E54-5538-5C0F-B6E5-D276DCD04C36', 'COMPLETE', 2, 'Executed successfully. Terminal.'),
  ('7A8E5DE3-C853-5B5F-9C04-C1DE0F690B66', '85D32E44-B86F-5C64-85A3-540826AEE9D9', '7E203E54-5538-5C0F-B6E5-D276DCD04C36', 'MICROSOFT', 1, 'A Microsoft personal account (the consumers tenant): the subject is the object id of home_account_id.'),
  ('1BE727CE-70FD-5F96-AE41-C2052C1D04B7', '99CDECE4-EF53-51EE-8C89-296B2FEA29C9', '54401618-CC05-53F1-8EA4-F7B8B47A5B63', 'PRIMITIVE', 1, 'Drawn by the client: its name is an entry of the client''s registry. Has no tree.'),
  ('D2B52447-ED63-5A07-BFB6-C25E51284264', '15FD2285-6A25-50FA-BE42-59083593CE40', '7E203E54-5538-5C0F-B6E5-D276DCD04C36', 'MANAGER', 0, 'Manager slot: the public contract the application calls (Operations, Maintenance, Interface).'),
  ('FFC0F1B8-3D09-522B-BF7A-C3434DC9E03B', '99CDECE4-EF53-51EE-8C89-296B2FEA29C9', '54401618-CC05-53F1-8EA4-F7B8B47A5B63', 'TEMPLATE', 3, 'A page: a tree and the model of the data it draws. A route names one; no node places one.'),
  ('23021AD5-8DC7-57F2-8DD6-C3870C7BBB3B', '0FF0798B-8671-59AF-A994-3E669BC54869', 'BF377AF7-BF95-5EE7-863D-84FA4669959B', 'REJECTED', 3, 'Declined.'),
  ('8C84B33B-1B5E-5DEC-A800-C4040B7B5384', '3E4DABC5-7E68-5992-9638-A048316D9B54', '7E203E54-5538-5C0F-B6E5-D276DCD04C36', 'PYTHON', 4, 'Python (pub_python_type).'),
  ('846DE40B-6B5C-5108-A655-C635F478CAE5', '3E4DABC5-7E68-5992-9638-A048316D9B54', '7E203E54-5538-5C0F-B6E5-D276DCD04C36', 'REACT', 12, 'The React client.'),
  ('5D0DB9B5-8587-5704-957A-C7F327D7F8B8', '2273991E-F0E9-54CB-9AE9-774A381482FE', '7E203E54-5538-5C0F-B6E5-D276DCD04C36', 'RPC', 1, 'The RPC gateway.'),
  ('01C3CD4D-6CAE-5FA1-935E-CA3455A6174B', '2E459717-EAAD-5B83-B7A7-4A0294F416F3', '7E203E54-5538-5C0F-B6E5-D276DCD04C36', 'MALFORMED_OP', 5, 'The op string does not parse as a URN.'),
  ('98DE9563-BBE5-5C69-A82A-CAC5A1D9B897', 'A33B0A6C-B02E-548C-B809-5BCD66AD0CE2', '7E203E54-5538-5C0F-B6E5-D276DCD04C36', 'FOREIGN_KEY', 1, 'Foreign key constraint. Source and target columns via constraint_columns junction.'),
  ('204E5477-4394-518E-9FF6-CCBA75B72F97', '3E4DABC5-7E68-5992-9638-A048316D9B54', '7E203E54-5538-5C0F-B6E5-D276DCD04C36', 'CPP_STL', 10, 'C++ with the standard library (pub_cpp_stl_type).'),
  ('CF70BFE5-9359-5D8B-94C5-CE414431AD94', '71E0A37D-5096-53C8-B277-A51504959A47', 'BF377AF7-BF95-5EE7-863D-84FA4669959B', 'CONTRADICTS', 6, 'Claims otherwise.'),
  ('74F83C9F-1645-5C97-B67B-CEC4FE251650', 'DF69A676-5444-5BE9-B1C6-F98BBCA89E96', '7E203E54-5538-5C0F-B6E5-D276DCD04C36', 'ANONYMOUS', 4, 'The anonymous account: what a request with no identity runs as.'),
  ('5AF1DAB3-7AFA-599C-993D-D020352E817D', '2E459717-EAAD-5B83-B7A7-4A0294F416F3', '7E203E54-5538-5C0F-B6E5-D276DCD04C36', 'REVOKED', 6, 'The grant or session was revoked.'),
  ('5F2B6BC8-AEF7-5FD4-B44A-D1944BCBD9B1', 'E0BB24CE-6991-5312-9C6D-D54758C316F4', '7E203E54-5538-5C0F-B6E5-D276DCD04C36', 'INHERITS', 1, 'The module is a subclass of the dependency and implements its declared functions.'),
  ('83098974-97BD-5378-A86A-D2F9CC1F8DA4', 'DF69A676-5444-5BE9-B1C6-F98BBCA89E96', '7E203E54-5538-5C0F-B6E5-D276DCD04C36', 'SYSTEM', 2, 'The system automation account: application work under seal.'),
  ('3D8B5EFE-BCCA-523C-B9DC-D40205D25ACE', 'E0BB24CE-6991-5312-9C6D-D54758C316F4', '7E203E54-5538-5C0F-B6E5-D276DCD04C36', 'REQUIRES', 0, 'The module resolves the dependency at startup (get_module) or takes it in its constructor.'),
  ('7DED67B8-FA8F-5B58-9BD2-D5AC1DC8043D', '2E459717-EAAD-5B83-B7A7-4A0294F416F3', 'F1954052-001D-5818-90DC-1953ADA7ABA1', 'UNSUPPORTED_GRANT_TYPE', 12, 'The token address does not serve that grant.'),
  ('3C0AE3BA-0D8C-5D0A-88A1-D62F9294FDF1', '2E459717-EAAD-5B83-B7A7-4A0294F416F3', 'F1954052-001D-5818-90DC-1953ADA7ABA1', 'INVALID_TARGET', 11, 'The token was asked for a resource that is not this server''s.'),
  ('D44406D6-6E9A-514C-9172-D95D0E296EBC', '8D45B743-0C9D-5DC9-9785-1E70DD0E2B33', '7E203E54-5538-5C0F-B6E5-D276DCD04C36', 'IDENTITY', 1, 'The gateway refused the claim.'),
  ('33679F2F-DA95-5712-B54E-DBC8E83C4FEE', '723BE7C9-9D6F-51AD-AEEF-802EFC16891A', 'BF377AF7-BF95-5EE7-863D-84FA4669959B', 'REFERENCE', 8, 'Facts to look up.'),
  ('C6893491-EF27-51D3-B00A-DC44379C02C8', '71E0A37D-5096-53C8-B277-A51504959A47', 'BF377AF7-BF95-5EE7-863D-84FA4669959B', 'SUPERSEDES', 3, 'Replaces it.'),
  ('EB4AC6F7-78D2-544C-B08F-DE1C8A857F52', '2273991E-F0E9-54CB-9AE9-774A381482FE', '7E203E54-5538-5C0F-B6E5-D276DCD04C36', 'WORKFLOW', 4, 'A workflow run.'),
  ('9FD39308-8BE0-5871-83CB-DE1E9FF977B0', 'A33B0A6C-B02E-548C-B809-5BCD66AD0CE2', '7E203E54-5538-5C0F-B6E5-D276DCD04C36', 'CHECK', 3, 'Check constraint. pub_expression on the constraint row holds the predicate.'),
  ('7E2B2ED7-A0D1-506F-9B3E-E37C079DEB09', '85D32E44-B86F-5C64-85A3-540826AEE9D9', '7E203E54-5538-5C0F-B6E5-D276DCD04C36', 'APPLE', 4, 'An Apple account.'),
  ('9AD3A001-BABF-549F-AE39-E464CF53C409', 'E3E7BEEC-9556-5AF6-847B-57AE69CA7FEB', '7E203E54-5538-5C0F-B6E5-D276DCD04C36', 'ROUTE', 1, 'A function answers a path.'),
  ('3D59FC1D-5480-5FEF-866E-E9ECE39C67BE', '723BE7C9-9D6F-51AD-AEEF-802EFC16891A', 'BF377AF7-BF95-5EE7-863D-84FA4669959B', 'CONFLICT', 11, 'A contradiction between entries.'),
  ('AE8E0476-DEDE-571A-9557-ECBD8A65B632', '2E459717-EAAD-5B83-B7A7-4A0294F416F3', 'F1954052-001D-5818-90DC-1953ADA7ABA1', 'INVALID_REQUEST', 8, 'An OAuth request is missing a value, or carries one of the wrong form.'),
  ('8BCC6858-DBF1-56BF-A711-EF9FD13F218C', '73B638C3-B0CC-55DE-B9D0-B6FA771ECEC3', 'BF377AF7-BF95-5EE7-863D-84FA4669959B', 'RECONSTRUCTED', 2, 'Put together from prose.'),
  ('82401D1B-A1BD-5BD8-BA38-F09B54161AB4', 'E0BB24CE-6991-5312-9C6D-D54758C316F4', '7E203E54-5538-5C0F-B6E5-D276DCD04C36', 'EXTENDS', 2, 'The privileged composition: the module is an extension over its concrete pair of the same role in the component it extends; the one dependency whose target need not be a Manager.'),
  ('89534EB8-4411-54AA-BE9A-F0F73A03C02A', '71E0A37D-5096-53C8-B277-A51504959A47', 'BF377AF7-BF95-5EE7-863D-84FA4669959B', 'VIOLATES', 7, 'An incident against a rule.'),
  ('F81DAED8-EE64-5781-AA4E-F2CEF039D14B', '0C970E82-C74A-53FB-AA16-59C320800D4E', 'BF377AF7-BF95-5EE7-863D-84FA4669959B', 'STRIP', 5, 'Cut what does not belong.'),
  ('FAB1AAC1-1625-51FB-B36E-F3155F61E099', 'DAE27C16-E2D5-5E30-9E53-4A3D5126457B', 'BF377AF7-BF95-5EE7-863D-84FA4669959B', 'READ', 1, 'A read.'),
  ('474F6FAD-12F5-5458-9BC5-F373C1C0D056', '2273991E-F0E9-54CB-9AE9-774A381482FE', '7E203E54-5538-5C0F-B6E5-D276DCD04C36', 'OAUTH', 8, 'The OAuth gateway.'),
  ('0D7B040C-B61D-53F4-A48B-F55C3ABA15AA', '3E4DABC5-7E68-5992-9638-A048316D9B54', '7E203E54-5538-5C0F-B6E5-D276DCD04C36', 'RUST', 7, 'Rust (pub_rust_type).'),
  ('FF0B6F79-EDAB-57ED-BCCF-F594140A4648', '0C970E82-C74A-53FB-AA16-59C320800D4E', 'BF377AF7-BF95-5EE7-863D-84FA4669959B', 'ABSTRACT', 3, 'A summary that should cite instead of restate.'),
  ('BA3C3029-143C-52DF-ADEF-F6AC58A719AB', 'CCF63679-15F3-508A-BBDE-DB96A3AC8AEB', 'BF377AF7-BF95-5EE7-863D-84FA4669959B', 'HUMAN', 2, 'A person said it: 1.0.'),
  ('26C9E81B-58C9-5D47-8C41-F6C36A24109D', '71E0A37D-5096-53C8-B277-A51504959A47', 'BF377AF7-BF95-5EE7-863D-84FA4669959B', 'DERIVED_FROM', 4, 'Comes from it.'),
  ('FBD3AEB0-6B7E-57EC-BA68-F83AC572F526', 'D75EC1F3-8798-5F4C-9F23-590E743DD3BB', '7E203E54-5538-5C0F-B6E5-D276DCD04C36', 'CACHED', 1, 'A block of pub_allocation_size numbers per call, served from the process cache; what is not used before a restart is lost.'),
  ('D60F035F-4473-5D48-9D45-F94D782A2C21', 'A33B0A6C-B02E-548C-B809-5BCD66AD0CE2', '7E203E54-5538-5C0F-B6E5-D276DCD04C36', 'PRIMARY_KEY', 0, 'Primary key constraint. One per table. Columns via constraint_columns junction.'),
  ('37387BFB-9A73-5650-AF66-FB99545EAD5D', '9CF48D52-E482-5FF5-9D16-4DB0313E2CBE', '7E203E54-5538-5C0F-B6E5-D276DCD04C36', 'CONTAINER', 2, 'The image: startup.sh, uvicorn on 0.0.0.0:8000, wherever the container runs.'),
  ('26736FEE-C2C8-5057-B7B2-FCB3339235E4', '2B810994-1AEE-535B-BDBF-3FEF06B3A199', 'BF377AF7-BF95-5EE7-863D-84FA4669959B', 'PRIMARY', 1, 'Its source.');

GO

INSERT INTO [dbo].[service_system_configuration]
  (key_guid, ref_package_guid, pub_key, pub_value)
VALUES
  ('518CD840-0D12-5601-84EF-87FA6FA0E67F', '7E203E54-5538-5C0F-B6E5-D276DCD04C36', 'database_version', '0.3.8');
GO

-- Indexes
CREATE NONCLUSTERED INDEX [IX_sau_display] ON [dbo].[system_accounts_users] ([pub_display]);
CREATE NONCLUSTERED INDEX [IX_sau_email] ON [dbo].[system_accounts_users] ([pub_email]);
CREATE NONCLUSTERED INDEX [IX_sau_organization] ON [dbo].[system_accounts_users] ([ref_organization_guid]);
CREATE NONCLUSTERED INDEX [IX_sae_user_revoked] ON [dbo].[system_accounts_entitlements] ([ref_user_guid], [pub_revoked_on]);
CREATE NONCLUSTERED INDEX [IX_som_organization_left] ON [dbo].[system_organizations_members] ([ref_organization_guid], [pub_left_on]);
CREATE NONCLUSTERED INDEX [IX_som_user] ON [dbo].[system_organizations_members] ([ref_user_guid]);
CREATE NONCLUSTERED INDEX [IX_swh_definition_finished] ON [dbo].[system_workflow_history] ([ref_definition_guid], [pub_finished_on]);
CREATE NONCLUSTERED INDEX [IX_swh_host] ON [dbo].[system_workflow_history] ([ref_host_guid]);
CREATE NONCLUSTERED INDEX [IX_ssd_context_guid] ON [dbo].[system_security_denials] ([ref_context_guid]);
CREATE NONCLUSTERED INDEX [IX_ssd_occurred] ON [dbo].[system_security_denials] ([pub_occurred_on]);
CREATE NONCLUSTERED INDEX [IX_sac_issued_context] ON [dbo].[system_accounts_clients] ([ref_issued_context_guid]);
CREATE NONCLUSTERED INDEX [IX_sac_organization] ON [dbo].[system_accounts_clients] ([ref_organization_guid]);
CREATE NONCLUSTERED INDEX [IX_sac_user] ON [dbo].[system_accounts_clients] ([ref_user_guid]);
CREATE NONCLUSTERED INDEX [IX_plh_library_guid] ON [etg].[primitives_libraries_hashes] ([ref_library_guid]);
CREATE NONCLUSTERED INDEX [IX_dc_table_guid] ON [etg].[db_columns] ([ref_table_guid]);
CREATE NONCLUSTERED INDEX [IX_dc_type_guid] ON [etg].[db_columns] ([ref_type_guid]);
CREATE NONCLUSTERED INDEX [IX_di_table_guid] ON [etg].[db_indexes] ([ref_table_guid]);
CREATE NONCLUSTERED INDEX [IX_satr_context_guid] ON [dbo].[system_audit_transactions] ([ref_context_guid]);
CREATE NONCLUSTERED INDEX [IX_satr_table_record] ON [dbo].[system_audit_transactions] ([ref_table_guid], [pub_record_number]);
CREATE NONCLUSTERED INDEX [IX_saa_consumer_guid] ON [dbo].[system_audit_allocations] ([ref_consumer_guid]);
CREATE NONCLUSTERED INDEX [IX_saa_sequence_issued] ON [dbo].[system_audit_allocations] ([ref_sequence_guid], [pub_issued_on]);
CREATE NONCLUSTERED INDEX [IX_ssrg_member_guid] ON [dbo].[service_security_roles_groups] ([ref_member_guid]);
CREATE NONCLUSTERED INDEX [IX_domf_model_guid] ON [etg].[db_operations_models_fields] ([ref_model_guid]);
CREATE NONCLUSTERED INDEX [IX_domf_type_guid] ON [etg].[db_operations_models_fields] ([ref_type_guid]);
CREATE NONCLUSTERED INDEX [IX_plf_library_guid] ON [etg].[primitives_libraries_functions] ([ref_library_guid]);
CREATE NONCLUSTERED INDEX [IX_ssco_actor_issued] ON [dbo].[system_security_contexts] ([ref_actor_guid], [pub_issued_on]);
CREATE NONCLUSTERED INDEX [IX_ssco_organization] ON [dbo].[system_security_contexts] ([ref_organization_guid]);
CREATE NONCLUSTERED INDEX [IX_ssco_parent_guid] ON [dbo].[system_security_contexts] ([ref_parent_context_guid]);
CREATE NONCLUSTERED INDEX [IX_ssco_principal_issued] ON [dbo].[system_security_contexts] ([ref_principal_guid], [pub_issued_on]);
CREATE NONCLUSTERED INDEX [IX_dic_index_guid] ON [etg].[db_indexes_columns] ([ref_index_guid]);
CREATE NONCLUSTERED INDEX [IX_dcc_constraint_guid] ON [etg].[db_constraints_columns] ([ref_constraint_guid]);
CREATE NONCLUSTERED INDEX [IX_dco_kind] ON [etg].[db_constraints] ([ref_kind_enum_guid]);
CREATE NONCLUSTERED INDEX [IX_dco_table_guid] ON [etg].[db_constraints] ([ref_table_guid]);
CREATE NONCLUSTERED INDEX [IX_cd_component] ON [etg].[components_dependencies] ([ref_component_guid]);
CREATE NONCLUSTERED INDEX [IX_cd_kind] ON [etg].[components_dependencies] ([ref_kind_enum_guid]);
CREATE NONCLUSTERED INDEX [IX_sdg_owner_user] ON [dbo].[system_discord_guilds] ([ref_owner_user_guid]);
CREATE NONCLUSTERED INDEX [IX_plmf_model_guid] ON [etg].[primitives_libraries_models_fields] ([ref_model_guid]);
CREATE NONCLUSTERED INDEX [IX_mf_module_guid] ON [etg].[modules_functions] ([ref_module_guid]);
CREATE NONCLUSTERED INDEX [IX_sase_organization] ON [dbo].[system_accounts_sessions] ([ref_organization_guid]);
CREATE NONCLUSTERED INDEX [IX_sase_user] ON [dbo].[system_accounts_sessions] ([ref_user_guid]);
CREATE NONCLUSTERED INDEX [IX_sdc_guild] ON [dbo].[system_discord_channels] ([ref_guild_guid]);
CREATE NONCLUSTERED INDEX [IX_sdc_user] ON [dbo].[system_discord_channels] ([ref_user_guid]);
CREATE NONCLUSTERED INDEX [IX_swq_status_created] ON [dbo].[system_workflow_queue] ([ref_status_enum_guid], [priv_created_on]);
CREATE NONCLUSTERED INDEX [IX_mmf_model_guid] ON [etg].[modules_models_fields] ([ref_model_guid]);
CREATE NONCLUSTERED INDEX [IX_m_component] ON [etg].[modules] ([ref_component_guid]);
CREATE NONCLUSTERED INDEX [IX_m_role] ON [etg].[modules] ([ref_role_enum_guid]);
CREATE NONCLUSTERED INDEX [IX_sh_status_heartbeat] ON [dbo].[service_hosts] ([ref_status_enum_guid], [pub_heartbeat_on]);
CREATE NONCLUSTERED INDEX [IX_md_kind] ON [etg].[modules_dependencies] ([ref_kind_enum_guid]);
CREATE NONCLUSTERED INDEX [IX_md_module_guid] ON [etg].[modules_dependencies] ([ref_module_guid]);
CREATE NONCLUSTERED INDEX [IX_e_module] ON [etg].[entrypoints] ([ref_module_guid]);
CREATE NONCLUSTERED INDEX [IX_sar_user_revoked] ON [dbo].[system_accounts_roles] ([ref_user_guid], [pub_revoked_on]);
CREATE NONCLUSTERED INDEX [IX_so_kind] ON [dbo].[system_organizations] ([ref_kind_enum_guid]);
CREATE NONCLUSTERED INDEX [IX_sai_user] ON [dbo].[system_accounts_identities] ([ref_user_guid]);

-- Constraints (PK, UNIQUE, CHECK)
ALTER TABLE [dbo].[system_accounts_users] ADD CONSTRAINT [PK_system_accounts_users] PRIMARY KEY CLUSTERED ([key_guid]);
ALTER TABLE [dbo].[system_accounts_entitlements] ADD CONSTRAINT [PK_system_accounts_entitlements] PRIMARY KEY CLUSTERED ([key_guid]);
ALTER TABLE [etg].[urn_functions_channels] ADD CONSTRAINT [PK_urn_functions_channels] PRIMARY KEY CLUSTERED ([key_guid]);
ALTER TABLE [etg].[urn_functions_channels] ADD CONSTRAINT [UQ_ufc_function_channel] UNIQUE NONCLUSTERED ([ref_function_guid], [ref_channel_enum_guid]);
ALTER TABLE [dbo].[system_organizations_members] ADD CONSTRAINT [PK_system_organizations_members] PRIMARY KEY CLUSTERED ([key_guid]);
ALTER TABLE [dbo].[system_organizations_members] ADD CONSTRAINT [UQ_som_organization_user] UNIQUE NONCLUSTERED ([ref_organization_guid], [ref_user_guid]);
ALTER TABLE [dbo].[system_organizations_members] ADD CONSTRAINT [UQ_som_record_number] UNIQUE NONCLUSTERED ([pub_record_number]);
ALTER TABLE [etg].[http_routes_urn_functions] ADD CONSTRAINT [PK_http_routes_urn_functions] PRIMARY KEY CLUSTERED ([key_guid]);
ALTER TABLE [etg].[http_routes_urn_functions] ADD CONSTRAINT [UQ_hruf_route] UNIQUE NONCLUSTERED ([ref_route_guid]);
ALTER TABLE [dbo].[system_workflow_history] ADD CONSTRAINT [PK_system_workflow_history] PRIMARY KEY CLUSTERED ([key_guid]);
ALTER TABLE [dbo].[service_system_configuration] ADD CONSTRAINT [PK_service_system_configuration] PRIMARY KEY CLUSTERED ([key_guid]);
ALTER TABLE [dbo].[service_system_configuration] ADD CONSTRAINT [UQ_ssc_key] UNIQUE NONCLUSTERED ([pub_key]);
ALTER TABLE [dbo].[system_security_denials] ADD CONSTRAINT [PK_system_security_denials] PRIMARY KEY CLUSTERED ([key_guid]);
ALTER TABLE [etg].[http_routes_modules_functions] ADD CONSTRAINT [PK_http_routes_modules_functions] PRIMARY KEY CLUSTERED ([key_guid]);
ALTER TABLE [etg].[http_routes_modules_functions] ADD CONSTRAINT [UQ_hrmf_route] UNIQUE NONCLUSTERED ([ref_route_guid]);
ALTER TABLE [etg].[modules_db_operations] ADD CONSTRAINT [PK_modules_db_operations] PRIMARY KEY CLUSTERED ([key_guid]);
ALTER TABLE [etg].[modules_db_operations] ADD CONSTRAINT [UQ_mdo_module_operation] UNIQUE NONCLUSTERED ([ref_module_guid], [ref_operation_guid]);
ALTER TABLE [dbo].[system_accounts_clients] ADD CONSTRAINT [PK_system_accounts_clients] PRIMARY KEY CLUSTERED ([key_guid]);
ALTER TABLE [dbo].[system_accounts_clients] ADD CONSTRAINT [UQ_sac_client_id] UNIQUE NONCLUSTERED ([pub_client_id]);
ALTER TABLE [dbo].[system_accounts_clients] ADD CONSTRAINT [UQ_sac_record_number] UNIQUE NONCLUSTERED ([pub_record_number]);
ALTER TABLE [etg].[primitives_libraries_hashes] ADD CONSTRAINT [PK_primitives_libraries_hashes] PRIMARY KEY CLUSTERED ([key_guid]);
ALTER TABLE [etg].[primitives_libraries_hashes] ADD CONSTRAINT [UQ_plh_artifact] UNIQUE NONCLUSTERED ([pub_artifact]);
ALTER TABLE [etg].[db_columns] ADD CONSTRAINT [PK_db_columns] PRIMARY KEY CLUSTERED ([key_guid]);
ALTER TABLE [etg].[db_columns] ADD CONSTRAINT [UQ_dc_table_name] UNIQUE NONCLUSTERED ([ref_table_guid], [pub_name]);
ALTER TABLE [etg].[db_columns] ADD CONSTRAINT [UQ_dc_table_ordinal] UNIQUE NONCLUSTERED ([ref_table_guid], [pub_ordinal]);
ALTER TABLE [etg].[db_indexes] ADD CONSTRAINT [PK_db_indexes] PRIMARY KEY CLUSTERED ([key_guid]);
ALTER TABLE [etg].[db_indexes] ADD CONSTRAINT [UQ_di_table_name] UNIQUE NONCLUSTERED ([ref_table_guid], [pub_name]);
ALTER TABLE [dbo].[system_audit_transactions] ADD CONSTRAINT [PK_system_audit_transactions] PRIMARY KEY CLUSTERED ([key_guid]);
ALTER TABLE [etg].[urn_subdomains_entitlements] ADD CONSTRAINT [PK_urn_subdomains_entitlements] PRIMARY KEY CLUSTERED ([key_guid]);
ALTER TABLE [etg].[urn_subdomains_entitlements] ADD CONSTRAINT [UQ_use_subdomain_entitlement] UNIQUE NONCLUSTERED ([ref_subdomain_guid], [ref_entitlement_guid]);
ALTER TABLE [dbo].[service_packages_tables] ADD CONSTRAINT [PK_service_packages_tables] PRIMARY KEY CLUSTERED ([key_guid]);
ALTER TABLE [dbo].[service_packages_tables] ADD CONSTRAINT [UQ_spt_table] UNIQUE NONCLUSTERED ([ref_table_guid]);
ALTER TABLE [etg].[primitives_enums] ADD CONSTRAINT [PK_primitives_enums] PRIMARY KEY CLUSTERED ([key_guid]);
ALTER TABLE [etg].[primitives_enums] ADD CONSTRAINT [UQ_pe_type_name] UNIQUE NONCLUSTERED ([ref_enum_type_guid], [pub_name]);
ALTER TABLE [etg].[primitives_enums] ADD CONSTRAINT [UQ_pe_type_value] UNIQUE NONCLUSTERED ([ref_enum_type_guid], [pub_value]);
ALTER TABLE [dbo].[system_audit_allocations] ADD CONSTRAINT [PK_system_audit_allocations] PRIMARY KEY CLUSTERED ([key_guid]);
ALTER TABLE [dbo].[service_security_roles_groups] ADD CONSTRAINT [PK_service_security_roles_groups] PRIMARY KEY CLUSTERED ([key_guid]);
ALTER TABLE [dbo].[service_security_roles_groups] ADD CONSTRAINT [UQ_ssrg_group_member] UNIQUE NONCLUSTERED ([ref_group_guid], [ref_member_guid]);
ALTER TABLE [etg].[db_operations_models_fields] ADD CONSTRAINT [PK_db_operations_models_fields] PRIMARY KEY CLUSTERED ([key_guid]);
ALTER TABLE [etg].[db_operations_models_fields] ADD CONSTRAINT [UQ_domf_model_name] UNIQUE NONCLUSTERED ([ref_model_guid], [pub_name]);
ALTER TABLE [etg].[db_operations_models_fields] ADD CONSTRAINT [UQ_domf_model_ordinal] UNIQUE NONCLUSTERED ([ref_model_guid], [pub_ordinal]);
ALTER TABLE [etg].[primitives_libraries_functions] ADD CONSTRAINT [PK_primitives_libraries_functions] PRIMARY KEY CLUSTERED ([key_guid]);
ALTER TABLE [etg].[primitives_libraries_functions] ADD CONSTRAINT [UQ_plf_library_name] UNIQUE NONCLUSTERED ([ref_library_guid], [pub_name]);
ALTER TABLE [dbo].[system_security_contexts] ADD CONSTRAINT [PK_system_security_contexts] PRIMARY KEY CLUSTERED ([key_guid]);
ALTER TABLE [dbo].[system_audit_sequences] ADD CONSTRAINT [PK_system_audit_sequences] PRIMARY KEY CLUSTERED ([key_guid]);
ALTER TABLE [dbo].[system_audit_sequences] ADD CONSTRAINT [UQ_sas_name] UNIQUE NONCLUSTERED ([pub_name]);
ALTER TABLE [etg].[db_operations_models] ADD CONSTRAINT [PK_db_operations_models] PRIMARY KEY CLUSTERED ([key_guid]);
ALTER TABLE [etg].[db_operations_models] ADD CONSTRAINT [UQ_dom_name] UNIQUE NONCLUSTERED ([pub_name]);
ALTER TABLE [etg].[http_routes_methods] ADD CONSTRAINT [PK_http_routes_methods] PRIMARY KEY CLUSTERED ([key_guid]);
ALTER TABLE [etg].[http_routes_methods] ADD CONSTRAINT [UQ_hrm_route_method] UNIQUE NONCLUSTERED ([ref_route_guid], [ref_method_enum_guid]);
ALTER TABLE [etg].[primitives_enums_types] ADD CONSTRAINT [PK_primitives_enums_types] PRIMARY KEY CLUSTERED ([key_guid]);
ALTER TABLE [etg].[primitives_enums_types] ADD CONSTRAINT [UQ_pet_name] UNIQUE NONCLUSTERED ([pub_name]);
ALTER TABLE [dbo].[service_audit_tables] ADD CONSTRAINT [PK_service_audit_tables] PRIMARY KEY CLUSTERED ([key_guid]);
ALTER TABLE [dbo].[service_audit_tables] ADD CONSTRAINT [UQ_sat_table] UNIQUE NONCLUSTERED ([ref_table_guid]);
ALTER TABLE [dbo].[service_packages_dependencies] ADD CONSTRAINT [PK_service_packages_dependencies] PRIMARY KEY CLUSTERED ([key_guid]);
ALTER TABLE [dbo].[service_packages_dependencies] ADD CONSTRAINT [UQ_spd_package_dependency] UNIQUE NONCLUSTERED ([ref_package_guid], [ref_dependency_guid]);
ALTER TABLE [dbo].[service_security_entitlements] ADD CONSTRAINT [PK_service_security_entitlements] PRIMARY KEY CLUSTERED ([key_guid]);
ALTER TABLE [dbo].[service_security_entitlements] ADD CONSTRAINT [UQ_sse_name] UNIQUE NONCLUSTERED ([pub_name]);
ALTER TABLE [etg].[http_routes] ADD CONSTRAINT [PK_http_routes] PRIMARY KEY CLUSTERED ([key_guid]);
ALTER TABLE [etg].[http_routes] ADD CONSTRAINT [UQ_hr_name] UNIQUE NONCLUSTERED ([pub_name]);
ALTER TABLE [etg].[http_routes] ADD CONSTRAINT [UQ_hr_ordinal] UNIQUE NONCLUSTERED ([pub_ordinal]);
ALTER TABLE [etg].[db_indexes_columns] ADD CONSTRAINT [PK_db_indexes_columns] PRIMARY KEY CLUSTERED ([key_guid]);
ALTER TABLE [etg].[db_indexes_columns] ADD CONSTRAINT [UQ_dic_index_column] UNIQUE NONCLUSTERED ([ref_index_guid], [ref_column_guid]);
ALTER TABLE [etg].[db_constraints_columns] ADD CONSTRAINT [PK_db_constraints_columns] PRIMARY KEY CLUSTERED ([key_guid]);
ALTER TABLE [etg].[db_constraints_columns] ADD CONSTRAINT [UQ_dcc_constraint_column] UNIQUE NONCLUSTERED ([ref_constraint_guid], [ref_column_guid]);
ALTER TABLE [etg].[db_constraints_columns] ADD CONSTRAINT [UQ_dcc_constraint_ordinal] UNIQUE NONCLUSTERED ([ref_constraint_guid], [pub_ordinal]);
ALTER TABLE [etg].[db_constraints] ADD CONSTRAINT [PK_db_constraints] PRIMARY KEY CLUSTERED ([key_guid]);
ALTER TABLE [etg].[db_constraints] ADD CONSTRAINT [UQ_dco_table_name] UNIQUE NONCLUSTERED ([ref_table_guid], [pub_name]);
ALTER TABLE [etg].[db_operations] ADD CONSTRAINT [PK_db_operations] PRIMARY KEY CLUSTERED ([key_guid]);
ALTER TABLE [etg].[db_operations] ADD CONSTRAINT [UQ_do_op] UNIQUE NONCLUSTERED ([pub_op]);
ALTER TABLE [etg].[components_dependencies] ADD CONSTRAINT [PK_components_dependencies] PRIMARY KEY CLUSTERED ([key_guid]);
ALTER TABLE [etg].[components_dependencies] ADD CONSTRAINT [UQ_cd_component_dependency] UNIQUE NONCLUSTERED ([ref_component_guid], [ref_dependency_guid]);
ALTER TABLE [etg].[primitives_libraries] ADD CONSTRAINT [PK_primitives_libraries] PRIMARY KEY CLUSTERED ([key_guid]);
ALTER TABLE [etg].[primitives_libraries] ADD CONSTRAINT [UQ_pl_name] UNIQUE NONCLUSTERED ([pub_name]);
ALTER TABLE [dbo].[system_discord_guilds] ADD CONSTRAINT [PK_system_discord_guilds] PRIMARY KEY CLUSTERED ([key_guid]);
ALTER TABLE [dbo].[system_discord_guilds] ADD CONSTRAINT [UQ_sdg_guild_id] UNIQUE NONCLUSTERED ([pub_guild_id]);
ALTER TABLE [etg].[primitives_libraries_models_fields] ADD CONSTRAINT [PK_primitives_libraries_models_fields] PRIMARY KEY CLUSTERED ([key_guid]);
ALTER TABLE [etg].[primitives_libraries_models_fields] ADD CONSTRAINT [UQ_plmf_model_name] UNIQUE NONCLUSTERED ([ref_model_guid], [pub_name]);
ALTER TABLE [etg].[primitives_libraries_models_fields] ADD CONSTRAINT [UQ_plmf_model_ordinal] UNIQUE NONCLUSTERED ([ref_model_guid], [pub_ordinal]);
ALTER TABLE [etg].[primitives_libraries_models_fields] ADD CONSTRAINT [CK_plmf_typed] CHECK (([ref_type_guid] IS NOT NULL AND [ref_type_model_guid] IS NULL OR [ref_type_guid] IS NULL AND [ref_type_model_guid] IS NOT NULL));
ALTER TABLE [etg].[http_routes_models] ADD CONSTRAINT [PK_http_routes_models] PRIMARY KEY CLUSTERED ([key_guid]);
ALTER TABLE [etg].[http_routes_models] ADD CONSTRAINT [UQ_hrmo_route] UNIQUE NONCLUSTERED ([ref_route_guid]);
ALTER TABLE [etg].[urn_domains_roles] ADD CONSTRAINT [PK_urn_domains_roles] PRIMARY KEY CLUSTERED ([key_guid]);
ALTER TABLE [etg].[urn_domains_roles] ADD CONSTRAINT [UQ_udr_domain_role] UNIQUE NONCLUSTERED ([ref_domain_guid], [ref_role_guid]);
ALTER TABLE [etg].[urn_domains] ADD CONSTRAINT [PK_urn_domains] PRIMARY KEY CLUSTERED ([key_guid]);
ALTER TABLE [etg].[urn_domains] ADD CONSTRAINT [UQ_ud_name] UNIQUE NONCLUSTERED ([pub_name]);
ALTER TABLE [dbo].[service_packages_manifest] ADD CONSTRAINT [PK_service_packages_manifest] PRIMARY KEY CLUSTERED ([key_guid]);
ALTER TABLE [dbo].[service_packages_manifest] ADD CONSTRAINT [UQ_spm_name] UNIQUE NONCLUSTERED ([pub_name]);
ALTER TABLE [etg].[modules_functions] ADD CONSTRAINT [PK_modules_functions] PRIMARY KEY CLUSTERED ([key_guid]);
ALTER TABLE [etg].[modules_functions] ADD CONSTRAINT [UQ_mf_module_name] UNIQUE NONCLUSTERED ([ref_module_guid], [pub_name]);
ALTER TABLE [etg].[components] ADD CONSTRAINT [PK_components] PRIMARY KEY CLUSTERED ([key_guid]);
ALTER TABLE [etg].[components] ADD CONSTRAINT [UQ_c_name] UNIQUE NONCLUSTERED ([pub_name]);
ALTER TABLE [dbo].[system_accounts_sessions] ADD CONSTRAINT [PK_system_accounts_sessions] PRIMARY KEY CLUSTERED ([key_guid]);
ALTER TABLE [dbo].[service_workflow_definitions] ADD CONSTRAINT [PK_service_workflow_definitions] PRIMARY KEY CLUSTERED ([key_guid]);
ALTER TABLE [dbo].[service_workflow_definitions] ADD CONSTRAINT [UQ_swd_name] UNIQUE NONCLUSTERED ([pub_name]);
ALTER TABLE [dbo].[system_discord_channels] ADD CONSTRAINT [PK_system_discord_channels] PRIMARY KEY CLUSTERED ([key_guid]);
ALTER TABLE [dbo].[system_discord_channels] ADD CONSTRAINT [UQ_sdc_channel_id] UNIQUE NONCLUSTERED ([pub_channel_id]);
ALTER TABLE [dbo].[system_discord_channels] ADD CONSTRAINT [CK_sdc_owner] CHECK (([ref_guild_guid] IS NOT NULL AND [ref_user_guid] IS NULL OR [ref_guild_guid] IS NULL AND [ref_user_guid] IS NOT NULL));
ALTER TABLE [etg].[urn_functions] ADD CONSTRAINT [PK_urn_functions] PRIMARY KEY CLUSTERED ([key_guid]);
ALTER TABLE [etg].[urn_functions] ADD CONSTRAINT [UQ_uf_urn] UNIQUE NONCLUSTERED ([ref_namespace_guid], [ref_domain_guid], [ref_subdomain_guid], [pub_name], [pub_version]);
ALTER TABLE [dbo].[system_workflow_queue] ADD CONSTRAINT [PK_system_workflow_queue] PRIMARY KEY CLUSTERED ([key_guid]);
ALTER TABLE [dbo].[service_security_roles] ADD CONSTRAINT [PK_service_security_roles] PRIMARY KEY CLUSTERED ([key_guid]);
ALTER TABLE [dbo].[service_security_roles] ADD CONSTRAINT [UQ_ssr_name] UNIQUE NONCLUSTERED ([pub_name]);
ALTER TABLE [etg].[db_tables] ADD CONSTRAINT [PK_db_tables] PRIMARY KEY CLUSTERED ([key_guid]);
ALTER TABLE [etg].[db_tables] ADD CONSTRAINT [UQ_dt_alias] UNIQUE NONCLUSTERED ([pub_alias]);
ALTER TABLE [etg].[db_tables] ADD CONSTRAINT [UQ_dt_schema_name] UNIQUE NONCLUSTERED ([pub_schema], [pub_name]);
ALTER TABLE [etg].[modules_models_fields] ADD CONSTRAINT [PK_modules_models_fields] PRIMARY KEY CLUSTERED ([key_guid]);
ALTER TABLE [etg].[modules_models_fields] ADD CONSTRAINT [UQ_mmf_model_name] UNIQUE NONCLUSTERED ([ref_model_guid], [pub_name]);
ALTER TABLE [etg].[modules_models_fields] ADD CONSTRAINT [UQ_mmf_model_ordinal] UNIQUE NONCLUSTERED ([ref_model_guid], [pub_ordinal]);
ALTER TABLE [etg].[modules_models_fields] ADD CONSTRAINT [CK_mmf_typed] CHECK (([ref_type_guid] IS NOT NULL AND [ref_type_model_guid] IS NULL OR [ref_type_guid] IS NULL AND [ref_type_model_guid] IS NOT NULL));
ALTER TABLE [etg].[modules] ADD CONSTRAINT [PK_modules] PRIMARY KEY CLUSTERED ([key_guid]);
ALTER TABLE [etg].[modules] ADD CONSTRAINT [UQ_m_name] UNIQUE NONCLUSTERED ([pub_name]);
ALTER TABLE [etg].[db_procedures] ADD CONSTRAINT [PK_db_procedures] PRIMARY KEY CLUSTERED ([key_guid]);
ALTER TABLE [etg].[db_procedures] ADD CONSTRAINT [UQ_dp_schema_name] UNIQUE NONCLUSTERED ([pub_schema], [pub_name]);
ALTER TABLE [dbo].[service_hosts] ADD CONSTRAINT [PK_service_hosts] PRIMARY KEY CLUSTERED ([key_guid]);
ALTER TABLE [etg].[modules_dependencies] ADD CONSTRAINT [PK_modules_dependencies] PRIMARY KEY CLUSTERED ([key_guid]);
ALTER TABLE [etg].[modules_dependencies] ADD CONSTRAINT [UQ_md_module_dependency] UNIQUE NONCLUSTERED ([ref_module_guid], [ref_dependency_guid]);
ALTER TABLE [etg].[primitives_libraries_models] ADD CONSTRAINT [PK_primitives_libraries_models] PRIMARY KEY CLUSTERED ([key_guid]);
ALTER TABLE [etg].[primitives_libraries_models] ADD CONSTRAINT [UQ_plm_name] UNIQUE NONCLUSTERED ([pub_name]);
ALTER TABLE [etg].[urn_subdomains] ADD CONSTRAINT [PK_urn_subdomains] PRIMARY KEY CLUSTERED ([key_guid]);
ALTER TABLE [etg].[urn_subdomains] ADD CONSTRAINT [UQ_us_name] UNIQUE NONCLUSTERED ([pub_name]);
ALTER TABLE [etg].[modules_models] ADD CONSTRAINT [PK_modules_models] PRIMARY KEY CLUSTERED ([key_guid]);
ALTER TABLE [etg].[modules_models] ADD CONSTRAINT [UQ_mm_name] UNIQUE NONCLUSTERED ([pub_name]);
ALTER TABLE [etg].[entrypoints] ADD CONSTRAINT [PK_entrypoints] PRIMARY KEY CLUSTERED ([key_guid]);
ALTER TABLE [etg].[entrypoints] ADD CONSTRAINT [UQ_e_engine_name] UNIQUE NONCLUSTERED ([ref_engine_enum_guid], [pub_name]);
ALTER TABLE [dbo].[system_accounts_roles] ADD CONSTRAINT [PK_system_accounts_roles] PRIMARY KEY CLUSTERED ([key_guid]);
ALTER TABLE [dbo].[system_organizations] ADD CONSTRAINT [PK_system_organizations] PRIMARY KEY CLUSTERED ([key_guid]);
ALTER TABLE [dbo].[system_organizations] ADD CONSTRAINT [UQ_so_kind_external] UNIQUE NONCLUSTERED ([ref_kind_enum_guid], [pub_external_id]);
ALTER TABLE [dbo].[system_accounts_identities] ADD CONSTRAINT [PK_system_accounts_identities] PRIMARY KEY CLUSTERED ([key_guid]);
ALTER TABLE [dbo].[system_accounts_identities] ADD CONSTRAINT [UQ_sai_provider_subject] UNIQUE NONCLUSTERED ([ref_provider_enum_guid], [pub_subject]);
ALTER TABLE [etg].[urn_namespaces] ADD CONSTRAINT [PK_urn_namespaces] PRIMARY KEY CLUSTERED ([key_guid]);
ALTER TABLE [etg].[urn_namespaces] ADD CONSTRAINT [UQ_un_name] UNIQUE NONCLUSTERED ([pub_name]);

-- Constraints (FOREIGN KEY)
ALTER TABLE [dbo].[system_accounts_users] ADD CONSTRAINT [FK_sau_kind] FOREIGN KEY ([ref_kind_enum_guid]) REFERENCES [etg].[primitives_enums] ([key_guid]);
ALTER TABLE [dbo].[system_accounts_users] ADD CONSTRAINT [FK_sau_organization] FOREIGN KEY ([ref_organization_guid]) REFERENCES [dbo].[system_organizations] ([key_guid]);
ALTER TABLE [dbo].[system_accounts_users] ADD CONSTRAINT [FK_sau_package] FOREIGN KEY ([ref_package_guid]) REFERENCES [dbo].[service_packages_manifest] ([key_guid]) ON DELETE CASCADE;
ALTER TABLE [dbo].[system_accounts_entitlements] ADD CONSTRAINT [FK_sae_entitlement] FOREIGN KEY ([ref_entitlement_guid]) REFERENCES [dbo].[service_security_entitlements] ([key_guid]);
ALTER TABLE [dbo].[system_accounts_entitlements] ADD CONSTRAINT [FK_sae_granted_context] FOREIGN KEY ([ref_granted_context_guid]) REFERENCES [dbo].[system_security_contexts] ([key_guid]);
ALTER TABLE [dbo].[system_accounts_entitlements] ADD CONSTRAINT [FK_sae_package] FOREIGN KEY ([ref_package_guid]) REFERENCES [dbo].[service_packages_manifest] ([key_guid]) ON DELETE CASCADE;
ALTER TABLE [dbo].[system_accounts_entitlements] ADD CONSTRAINT [FK_sae_revoked_context] FOREIGN KEY ([ref_revoked_context_guid]) REFERENCES [dbo].[system_security_contexts] ([key_guid]);
ALTER TABLE [dbo].[system_accounts_entitlements] ADD CONSTRAINT [FK_sae_user] FOREIGN KEY ([ref_user_guid]) REFERENCES [dbo].[system_accounts_users] ([key_guid]);
ALTER TABLE [etg].[urn_functions_channels] ADD CONSTRAINT [FK_ufc_channel] FOREIGN KEY ([ref_channel_enum_guid]) REFERENCES [etg].[primitives_enums] ([key_guid]);
ALTER TABLE [etg].[urn_functions_channels] ADD CONSTRAINT [FK_ufc_function] FOREIGN KEY ([ref_function_guid]) REFERENCES [etg].[urn_functions] ([key_guid]);
ALTER TABLE [etg].[urn_functions_channels] ADD CONSTRAINT [FK_ufc_package] FOREIGN KEY ([ref_package_guid]) REFERENCES [dbo].[service_packages_manifest] ([key_guid]) ON DELETE CASCADE;
ALTER TABLE [dbo].[system_organizations_members] ADD CONSTRAINT [FK_som_organization] FOREIGN KEY ([ref_organization_guid]) REFERENCES [dbo].[system_organizations] ([key_guid]);
ALTER TABLE [dbo].[system_organizations_members] ADD CONSTRAINT [FK_som_package] FOREIGN KEY ([ref_package_guid]) REFERENCES [dbo].[service_packages_manifest] ([key_guid]) ON DELETE CASCADE;
ALTER TABLE [dbo].[system_organizations_members] ADD CONSTRAINT [FK_som_role] FOREIGN KEY ([ref_role_enum_guid]) REFERENCES [etg].[primitives_enums] ([key_guid]);
ALTER TABLE [dbo].[system_organizations_members] ADD CONSTRAINT [FK_som_user] FOREIGN KEY ([ref_user_guid]) REFERENCES [dbo].[system_accounts_users] ([key_guid]);
ALTER TABLE [etg].[http_routes_urn_functions] ADD CONSTRAINT [FK_hruf_package] FOREIGN KEY ([ref_package_guid]) REFERENCES [dbo].[service_packages_manifest] ([key_guid]) ON DELETE CASCADE;
ALTER TABLE [etg].[http_routes_urn_functions] ADD CONSTRAINT [FK_hruf_request] FOREIGN KEY ([ref_request_enum_guid]) REFERENCES [etg].[primitives_enums] ([key_guid]);
ALTER TABLE [etg].[http_routes_urn_functions] ADD CONSTRAINT [FK_hruf_response] FOREIGN KEY ([ref_response_enum_guid]) REFERENCES [etg].[primitives_enums] ([key_guid]);
ALTER TABLE [etg].[http_routes_urn_functions] ADD CONSTRAINT [FK_hruf_route] FOREIGN KEY ([ref_route_guid]) REFERENCES [etg].[http_routes] ([key_guid]);
ALTER TABLE [etg].[http_routes_urn_functions] ADD CONSTRAINT [FK_hruf_urn_function] FOREIGN KEY ([ref_urn_function_guid]) REFERENCES [etg].[urn_functions] ([key_guid]);
ALTER TABLE [dbo].[system_workflow_history] ADD CONSTRAINT [FK_swh_actor] FOREIGN KEY ([ref_actor_guid]) REFERENCES [dbo].[system_accounts_users] ([key_guid]);
ALTER TABLE [dbo].[system_workflow_history] ADD CONSTRAINT [FK_swh_context] FOREIGN KEY ([ref_context_guid]) REFERENCES [dbo].[system_security_contexts] ([key_guid]);
ALTER TABLE [dbo].[system_workflow_history] ADD CONSTRAINT [FK_swh_definition] FOREIGN KEY ([ref_definition_guid]) REFERENCES [dbo].[service_workflow_definitions] ([key_guid]);
ALTER TABLE [dbo].[system_workflow_history] ADD CONSTRAINT [FK_swh_disposition] FOREIGN KEY ([ref_disposition_enum_guid]) REFERENCES [etg].[primitives_enums] ([key_guid]);
ALTER TABLE [dbo].[system_workflow_history] ADD CONSTRAINT [FK_swh_host] FOREIGN KEY ([ref_host_guid]) REFERENCES [dbo].[service_hosts] ([key_guid]);
ALTER TABLE [dbo].[system_workflow_history] ADD CONSTRAINT [FK_swh_package] FOREIGN KEY ([ref_package_guid]) REFERENCES [dbo].[service_packages_manifest] ([key_guid]) ON DELETE CASCADE;
ALTER TABLE [dbo].[system_workflow_history] ADD CONSTRAINT [FK_swh_principal] FOREIGN KEY ([ref_principal_guid]) REFERENCES [dbo].[system_accounts_users] ([key_guid]);
ALTER TABLE [dbo].[system_workflow_history] ADD CONSTRAINT [FK_swh_status] FOREIGN KEY ([ref_status_enum_guid]) REFERENCES [etg].[primitives_enums] ([key_guid]);
ALTER TABLE [dbo].[service_system_configuration] ADD CONSTRAINT [FK_ssc_package] FOREIGN KEY ([ref_package_guid]) REFERENCES [dbo].[service_packages_manifest] ([key_guid]) ON DELETE CASCADE;
ALTER TABLE [dbo].[system_security_denials] ADD CONSTRAINT [FK_ssd_context] FOREIGN KEY ([ref_context_guid]) REFERENCES [dbo].[system_security_contexts] ([key_guid]);
ALTER TABLE [dbo].[system_security_denials] ADD CONSTRAINT [FK_ssd_host] FOREIGN KEY ([ref_host_guid]) REFERENCES [dbo].[service_hosts] ([key_guid]);
ALTER TABLE [dbo].[system_security_denials] ADD CONSTRAINT [FK_ssd_layer] FOREIGN KEY ([ref_layer_enum_guid]) REFERENCES [etg].[primitives_enums] ([key_guid]);
ALTER TABLE [dbo].[system_security_denials] ADD CONSTRAINT [FK_ssd_package] FOREIGN KEY ([ref_package_guid]) REFERENCES [dbo].[service_packages_manifest] ([key_guid]) ON DELETE CASCADE;
ALTER TABLE [dbo].[system_security_denials] ADD CONSTRAINT [FK_ssd_reason] FOREIGN KEY ([ref_reason_enum_guid]) REFERENCES [etg].[primitives_enums] ([key_guid]);
ALTER TABLE [etg].[http_routes_modules_functions] ADD CONSTRAINT [FK_hrmf_module_function] FOREIGN KEY ([ref_module_function_guid]) REFERENCES [etg].[modules_functions] ([key_guid]);
ALTER TABLE [etg].[http_routes_modules_functions] ADD CONSTRAINT [FK_hrmf_package] FOREIGN KEY ([ref_package_guid]) REFERENCES [dbo].[service_packages_manifest] ([key_guid]) ON DELETE CASCADE;
ALTER TABLE [etg].[http_routes_modules_functions] ADD CONSTRAINT [FK_hrmf_route] FOREIGN KEY ([ref_route_guid]) REFERENCES [etg].[http_routes] ([key_guid]);
ALTER TABLE [etg].[primitives_types] ADD CONSTRAINT [FK_pt_package] FOREIGN KEY ([ref_package_guid]) REFERENCES [dbo].[service_packages_manifest] ([key_guid]) ON DELETE CASCADE;
ALTER TABLE [etg].[modules_db_operations] ADD CONSTRAINT [FK_mdo_module] FOREIGN KEY ([ref_module_guid]) REFERENCES [etg].[modules] ([key_guid]);
ALTER TABLE [etg].[modules_db_operations] ADD CONSTRAINT [FK_mdo_operation] FOREIGN KEY ([ref_operation_guid]) REFERENCES [etg].[db_operations] ([key_guid]);
ALTER TABLE [etg].[modules_db_operations] ADD CONSTRAINT [FK_mdo_package] FOREIGN KEY ([ref_package_guid]) REFERENCES [dbo].[service_packages_manifest] ([key_guid]) ON DELETE CASCADE;
ALTER TABLE [dbo].[system_accounts_clients] ADD CONSTRAINT [FK_sac_issued_context] FOREIGN KEY ([ref_issued_context_guid]) REFERENCES [dbo].[system_security_contexts] ([key_guid]);
ALTER TABLE [dbo].[system_accounts_clients] ADD CONSTRAINT [FK_sac_organization] FOREIGN KEY ([ref_organization_guid]) REFERENCES [dbo].[system_organizations] ([key_guid]);
ALTER TABLE [dbo].[system_accounts_clients] ADD CONSTRAINT [FK_sac_package] FOREIGN KEY ([ref_package_guid]) REFERENCES [dbo].[service_packages_manifest] ([key_guid]) ON DELETE CASCADE;
ALTER TABLE [dbo].[system_accounts_clients] ADD CONSTRAINT [FK_sac_user] FOREIGN KEY ([ref_user_guid]) REFERENCES [dbo].[system_accounts_users] ([key_guid]);
ALTER TABLE [etg].[primitives_libraries_hashes] ADD CONSTRAINT [FK_plh_library] FOREIGN KEY ([ref_library_guid]) REFERENCES [etg].[primitives_libraries] ([key_guid]);
ALTER TABLE [etg].[primitives_libraries_hashes] ADD CONSTRAINT [FK_plh_package] FOREIGN KEY ([ref_package_guid]) REFERENCES [dbo].[service_packages_manifest] ([key_guid]) ON DELETE CASCADE;
ALTER TABLE [etg].[db_columns] ADD CONSTRAINT [FK_dc_package] FOREIGN KEY ([ref_package_guid]) REFERENCES [dbo].[service_packages_manifest] ([key_guid]) ON DELETE CASCADE;
ALTER TABLE [etg].[db_columns] ADD CONSTRAINT [FK_dc_table] FOREIGN KEY ([ref_table_guid]) REFERENCES [etg].[db_tables] ([key_guid]);
ALTER TABLE [etg].[db_columns] ADD CONSTRAINT [FK_dc_type] FOREIGN KEY ([ref_type_guid]) REFERENCES [etg].[primitives_types] ([key_guid]);
ALTER TABLE [etg].[db_indexes] ADD CONSTRAINT [FK_di_package] FOREIGN KEY ([ref_package_guid]) REFERENCES [dbo].[service_packages_manifest] ([key_guid]) ON DELETE CASCADE;
ALTER TABLE [etg].[db_indexes] ADD CONSTRAINT [FK_di_table] FOREIGN KEY ([ref_table_guid]) REFERENCES [etg].[db_tables] ([key_guid]);
ALTER TABLE [dbo].[system_audit_transactions] ADD CONSTRAINT [FK_satr_context] FOREIGN KEY ([ref_context_guid]) REFERENCES [dbo].[system_security_contexts] ([key_guid]);
ALTER TABLE [dbo].[system_audit_transactions] ADD CONSTRAINT [FK_satr_kind] FOREIGN KEY ([ref_kind_enum_guid]) REFERENCES [etg].[primitives_enums] ([key_guid]);
ALTER TABLE [dbo].[system_audit_transactions] ADD CONSTRAINT [FK_satr_package] FOREIGN KEY ([ref_package_guid]) REFERENCES [dbo].[service_packages_manifest] ([key_guid]) ON DELETE CASCADE;
ALTER TABLE [dbo].[system_audit_transactions] ADD CONSTRAINT [FK_satr_table] FOREIGN KEY ([ref_table_guid]) REFERENCES [etg].[db_tables] ([key_guid]);
ALTER TABLE [etg].[urn_subdomains_entitlements] ADD CONSTRAINT [FK_use_entitlement] FOREIGN KEY ([ref_entitlement_guid]) REFERENCES [dbo].[service_security_entitlements] ([key_guid]);
ALTER TABLE [etg].[urn_subdomains_entitlements] ADD CONSTRAINT [FK_use_package] FOREIGN KEY ([ref_package_guid]) REFERENCES [dbo].[service_packages_manifest] ([key_guid]) ON DELETE CASCADE;
ALTER TABLE [etg].[urn_subdomains_entitlements] ADD CONSTRAINT [FK_use_subdomain] FOREIGN KEY ([ref_subdomain_guid]) REFERENCES [etg].[urn_subdomains] ([key_guid]);
ALTER TABLE [dbo].[service_packages_tables] ADD CONSTRAINT [FK_spt_package] FOREIGN KEY ([ref_package_guid]) REFERENCES [dbo].[service_packages_manifest] ([key_guid]) ON DELETE CASCADE;
ALTER TABLE [dbo].[service_packages_tables] ADD CONSTRAINT [FK_spt_table] FOREIGN KEY ([ref_table_guid]) REFERENCES [etg].[db_tables] ([key_guid]);
ALTER TABLE [etg].[primitives_enums] ADD CONSTRAINT [FK_pe_enum_type] FOREIGN KEY ([ref_enum_type_guid]) REFERENCES [etg].[primitives_enums_types] ([key_guid]);
ALTER TABLE [etg].[primitives_enums] ADD CONSTRAINT [FK_pe_package] FOREIGN KEY ([ref_package_guid]) REFERENCES [dbo].[service_packages_manifest] ([key_guid]) ON DELETE CASCADE;
ALTER TABLE [dbo].[system_audit_allocations] ADD CONSTRAINT [FK_saa_context] FOREIGN KEY ([ref_context_guid]) REFERENCES [dbo].[system_security_contexts] ([key_guid]);
ALTER TABLE [dbo].[system_audit_allocations] ADD CONSTRAINT [FK_saa_module] FOREIGN KEY ([ref_module_guid]) REFERENCES [etg].[modules] ([key_guid]);
ALTER TABLE [dbo].[system_audit_allocations] ADD CONSTRAINT [FK_saa_package] FOREIGN KEY ([ref_package_guid]) REFERENCES [dbo].[service_packages_manifest] ([key_guid]) ON DELETE CASCADE;
ALTER TABLE [dbo].[system_audit_allocations] ADD CONSTRAINT [FK_saa_sequence] FOREIGN KEY ([ref_sequence_guid]) REFERENCES [dbo].[system_audit_sequences] ([key_guid]);
ALTER TABLE [dbo].[service_security_roles_groups] ADD CONSTRAINT [FK_ssrg_group] FOREIGN KEY ([ref_group_guid]) REFERENCES [dbo].[service_security_roles] ([key_guid]);
ALTER TABLE [dbo].[service_security_roles_groups] ADD CONSTRAINT [FK_ssrg_member] FOREIGN KEY ([ref_member_guid]) REFERENCES [dbo].[service_security_roles] ([key_guid]);
ALTER TABLE [dbo].[service_security_roles_groups] ADD CONSTRAINT [FK_ssrg_package] FOREIGN KEY ([ref_package_guid]) REFERENCES [dbo].[service_packages_manifest] ([key_guid]) ON DELETE CASCADE;
ALTER TABLE [etg].[db_operations_models_fields] ADD CONSTRAINT [FK_domf_model] FOREIGN KEY ([ref_model_guid]) REFERENCES [etg].[db_operations_models] ([key_guid]);
ALTER TABLE [etg].[db_operations_models_fields] ADD CONSTRAINT [FK_domf_package] FOREIGN KEY ([ref_package_guid]) REFERENCES [dbo].[service_packages_manifest] ([key_guid]) ON DELETE CASCADE;
ALTER TABLE [etg].[db_operations_models_fields] ADD CONSTRAINT [FK_domf_type] FOREIGN KEY ([ref_type_guid]) REFERENCES [etg].[primitives_types] ([key_guid]);
ALTER TABLE [etg].[primitives_libraries_functions] ADD CONSTRAINT [FK_plf_input_model] FOREIGN KEY ([ref_input_model_guid]) REFERENCES [etg].[primitives_libraries_models] ([key_guid]);
ALTER TABLE [etg].[primitives_libraries_functions] ADD CONSTRAINT [FK_plf_library] FOREIGN KEY ([ref_library_guid]) REFERENCES [etg].[primitives_libraries] ([key_guid]);
ALTER TABLE [etg].[primitives_libraries_functions] ADD CONSTRAINT [FK_plf_output_model] FOREIGN KEY ([ref_output_model_guid]) REFERENCES [etg].[primitives_libraries_models] ([key_guid]);
ALTER TABLE [etg].[primitives_libraries_functions] ADD CONSTRAINT [FK_plf_package] FOREIGN KEY ([ref_package_guid]) REFERENCES [dbo].[service_packages_manifest] ([key_guid]) ON DELETE CASCADE;
ALTER TABLE [dbo].[system_security_contexts] ADD CONSTRAINT [FK_ssco_actor] FOREIGN KEY ([ref_actor_guid]) REFERENCES [dbo].[system_accounts_users] ([key_guid]);
ALTER TABLE [dbo].[system_security_contexts] ADD CONSTRAINT [FK_ssco_channel] FOREIGN KEY ([ref_channel_enum_guid]) REFERENCES [etg].[primitives_enums] ([key_guid]);
ALTER TABLE [dbo].[system_security_contexts] ADD CONSTRAINT [FK_ssco_host] FOREIGN KEY ([ref_host_guid]) REFERENCES [dbo].[service_hosts] ([key_guid]);
ALTER TABLE [dbo].[system_security_contexts] ADD CONSTRAINT [FK_ssco_organization] FOREIGN KEY ([ref_organization_guid]) REFERENCES [dbo].[system_organizations] ([key_guid]);
ALTER TABLE [dbo].[system_security_contexts] ADD CONSTRAINT [FK_ssco_package] FOREIGN KEY ([ref_package_guid]) REFERENCES [dbo].[service_packages_manifest] ([key_guid]) ON DELETE CASCADE;
ALTER TABLE [dbo].[system_security_contexts] ADD CONSTRAINT [FK_ssco_parent] FOREIGN KEY ([ref_parent_context_guid]) REFERENCES [dbo].[system_security_contexts] ([key_guid]);
ALTER TABLE [dbo].[system_security_contexts] ADD CONSTRAINT [FK_ssco_principal] FOREIGN KEY ([ref_principal_guid]) REFERENCES [dbo].[system_accounts_users] ([key_guid]);
ALTER TABLE [dbo].[system_audit_sequences] ADD CONSTRAINT [FK_sas_kind] FOREIGN KEY ([ref_kind_enum_guid]) REFERENCES [etg].[primitives_enums] ([key_guid]);
ALTER TABLE [dbo].[system_audit_sequences] ADD CONSTRAINT [FK_sas_package] FOREIGN KEY ([ref_package_guid]) REFERENCES [dbo].[service_packages_manifest] ([key_guid]) ON DELETE CASCADE;
ALTER TABLE [etg].[db_operations_models] ADD CONSTRAINT [FK_dom_package] FOREIGN KEY ([ref_package_guid]) REFERENCES [dbo].[service_packages_manifest] ([key_guid]) ON DELETE CASCADE;
ALTER TABLE [etg].[http_routes_methods] ADD CONSTRAINT [FK_hrm_method] FOREIGN KEY ([ref_method_enum_guid]) REFERENCES [etg].[primitives_enums] ([key_guid]);
ALTER TABLE [etg].[http_routes_methods] ADD CONSTRAINT [FK_hrm_package] FOREIGN KEY ([ref_package_guid]) REFERENCES [dbo].[service_packages_manifest] ([key_guid]) ON DELETE CASCADE;
ALTER TABLE [etg].[http_routes_methods] ADD CONSTRAINT [FK_hrm_route] FOREIGN KEY ([ref_route_guid]) REFERENCES [etg].[http_routes] ([key_guid]);
ALTER TABLE [etg].[primitives_enums_types] ADD CONSTRAINT [FK_pet_package] FOREIGN KEY ([ref_package_guid]) REFERENCES [dbo].[service_packages_manifest] ([key_guid]) ON DELETE CASCADE;
ALTER TABLE [dbo].[service_audit_tables] ADD CONSTRAINT [FK_sat_package] FOREIGN KEY ([ref_package_guid]) REFERENCES [dbo].[service_packages_manifest] ([key_guid]) ON DELETE CASCADE;
ALTER TABLE [dbo].[service_audit_tables] ADD CONSTRAINT [FK_sat_table] FOREIGN KEY ([ref_table_guid]) REFERENCES [etg].[db_tables] ([key_guid]);
ALTER TABLE [dbo].[service_packages_dependencies] ADD CONSTRAINT [FK_spd_dependency] FOREIGN KEY ([ref_dependency_guid]) REFERENCES [dbo].[service_packages_manifest] ([key_guid]);
ALTER TABLE [dbo].[service_packages_dependencies] ADD CONSTRAINT [FK_spd_package] FOREIGN KEY ([ref_package_guid]) REFERENCES [dbo].[service_packages_manifest] ([key_guid]) ON DELETE CASCADE;
ALTER TABLE [dbo].[service_security_entitlements] ADD CONSTRAINT [FK_sse_package] FOREIGN KEY ([ref_package_guid]) REFERENCES [dbo].[service_packages_manifest] ([key_guid]) ON DELETE CASCADE;
ALTER TABLE [etg].[http_routes] ADD CONSTRAINT [FK_hr_ecosystem] FOREIGN KEY ([ref_ecosystem_enum_guid]) REFERENCES [etg].[primitives_enums] ([key_guid]);
ALTER TABLE [etg].[http_routes] ADD CONSTRAINT [FK_hr_kind] FOREIGN KEY ([ref_kind_enum_guid]) REFERENCES [etg].[primitives_enums] ([key_guid]);
ALTER TABLE [etg].[http_routes] ADD CONSTRAINT [FK_hr_mode] FOREIGN KEY ([ref_mode_enum_guid]) REFERENCES [etg].[primitives_enums] ([key_guid]);
ALTER TABLE [etg].[http_routes] ADD CONSTRAINT [FK_hr_module] FOREIGN KEY ([ref_module_guid]) REFERENCES [etg].[modules] ([key_guid]);
ALTER TABLE [etg].[http_routes] ADD CONSTRAINT [FK_hr_package] FOREIGN KEY ([ref_package_guid]) REFERENCES [dbo].[service_packages_manifest] ([key_guid]) ON DELETE CASCADE;
ALTER TABLE [etg].[db_indexes_columns] ADD CONSTRAINT [FK_dic_column] FOREIGN KEY ([ref_column_guid]) REFERENCES [etg].[db_columns] ([key_guid]);
ALTER TABLE [etg].[db_indexes_columns] ADD CONSTRAINT [FK_dic_index] FOREIGN KEY ([ref_index_guid]) REFERENCES [etg].[db_indexes] ([key_guid]);
ALTER TABLE [etg].[db_indexes_columns] ADD CONSTRAINT [FK_dic_package] FOREIGN KEY ([ref_package_guid]) REFERENCES [dbo].[service_packages_manifest] ([key_guid]) ON DELETE CASCADE;
ALTER TABLE [etg].[db_constraints_columns] ADD CONSTRAINT [FK_dcc_column] FOREIGN KEY ([ref_column_guid]) REFERENCES [etg].[db_columns] ([key_guid]);
ALTER TABLE [etg].[db_constraints_columns] ADD CONSTRAINT [FK_dcc_constraint] FOREIGN KEY ([ref_constraint_guid]) REFERENCES [etg].[db_constraints] ([key_guid]);
ALTER TABLE [etg].[db_constraints_columns] ADD CONSTRAINT [FK_dcc_package] FOREIGN KEY ([ref_package_guid]) REFERENCES [dbo].[service_packages_manifest] ([key_guid]) ON DELETE CASCADE;
ALTER TABLE [etg].[db_constraints_columns] ADD CONSTRAINT [FK_dcc_ref_column] FOREIGN KEY ([ref_referenced_column_guid]) REFERENCES [etg].[db_columns] ([key_guid]);
ALTER TABLE [etg].[db_constraints] ADD CONSTRAINT [FK_dco_kind] FOREIGN KEY ([ref_kind_enum_guid]) REFERENCES [etg].[primitives_enums] ([key_guid]);
ALTER TABLE [etg].[db_constraints] ADD CONSTRAINT [FK_dco_package] FOREIGN KEY ([ref_package_guid]) REFERENCES [dbo].[service_packages_manifest] ([key_guid]) ON DELETE CASCADE;
ALTER TABLE [etg].[db_constraints] ADD CONSTRAINT [FK_dco_ref_table] FOREIGN KEY ([ref_referenced_table_guid]) REFERENCES [etg].[db_tables] ([key_guid]);
ALTER TABLE [etg].[db_constraints] ADD CONSTRAINT [FK_dco_table] FOREIGN KEY ([ref_table_guid]) REFERENCES [etg].[db_tables] ([key_guid]);
ALTER TABLE [etg].[db_operations] ADD CONSTRAINT [FK_do_input_model] FOREIGN KEY ([ref_input_model_guid]) REFERENCES [etg].[db_operations_models] ([key_guid]);
ALTER TABLE [etg].[db_operations] ADD CONSTRAINT [FK_do_output_model] FOREIGN KEY ([ref_output_model_guid]) REFERENCES [etg].[db_operations_models] ([key_guid]);
ALTER TABLE [etg].[db_operations] ADD CONSTRAINT [FK_do_package] FOREIGN KEY ([ref_package_guid]) REFERENCES [dbo].[service_packages_manifest] ([key_guid]) ON DELETE CASCADE;
ALTER TABLE [etg].[components_dependencies] ADD CONSTRAINT [FK_cd_component] FOREIGN KEY ([ref_component_guid]) REFERENCES [etg].[components] ([key_guid]);
ALTER TABLE [etg].[components_dependencies] ADD CONSTRAINT [FK_cd_dependency] FOREIGN KEY ([ref_dependency_guid]) REFERENCES [etg].[components] ([key_guid]);
ALTER TABLE [etg].[components_dependencies] ADD CONSTRAINT [FK_cd_kind] FOREIGN KEY ([ref_kind_enum_guid]) REFERENCES [etg].[primitives_enums] ([key_guid]);
ALTER TABLE [etg].[components_dependencies] ADD CONSTRAINT [FK_cd_package] FOREIGN KEY ([ref_package_guid]) REFERENCES [dbo].[service_packages_manifest] ([key_guid]) ON DELETE CASCADE;
ALTER TABLE [etg].[primitives_libraries] ADD CONSTRAINT [FK_pl_package] FOREIGN KEY ([ref_package_guid]) REFERENCES [dbo].[service_packages_manifest] ([key_guid]) ON DELETE CASCADE;
ALTER TABLE [dbo].[system_discord_guilds] ADD CONSTRAINT [FK_sdg_organization] FOREIGN KEY ([ref_organization_guid]) REFERENCES [dbo].[system_organizations] ([key_guid]);
ALTER TABLE [dbo].[system_discord_guilds] ADD CONSTRAINT [FK_sdg_owner_user] FOREIGN KEY ([ref_owner_user_guid]) REFERENCES [dbo].[system_accounts_users] ([key_guid]);
ALTER TABLE [dbo].[system_discord_guilds] ADD CONSTRAINT [FK_sdg_package] FOREIGN KEY ([ref_package_guid]) REFERENCES [dbo].[service_packages_manifest] ([key_guid]) ON DELETE CASCADE;
ALTER TABLE [etg].[primitives_libraries_models_fields] ADD CONSTRAINT [FK_plmf_model] FOREIGN KEY ([ref_model_guid]) REFERENCES [etg].[primitives_libraries_models] ([key_guid]);
ALTER TABLE [etg].[primitives_libraries_models_fields] ADD CONSTRAINT [FK_plmf_package] FOREIGN KEY ([ref_package_guid]) REFERENCES [dbo].[service_packages_manifest] ([key_guid]) ON DELETE CASCADE;
ALTER TABLE [etg].[primitives_libraries_models_fields] ADD CONSTRAINT [FK_plmf_type] FOREIGN KEY ([ref_type_guid]) REFERENCES [etg].[primitives_types] ([key_guid]);
ALTER TABLE [etg].[primitives_libraries_models_fields] ADD CONSTRAINT [FK_plmf_type_model] FOREIGN KEY ([ref_type_model_guid]) REFERENCES [etg].[primitives_libraries_models] ([key_guid]);
ALTER TABLE [etg].[http_routes_models] ADD CONSTRAINT [FK_hrmo_input_model] FOREIGN KEY ([ref_input_model_guid]) REFERENCES [etg].[modules_models] ([key_guid]);
ALTER TABLE [etg].[http_routes_models] ADD CONSTRAINT [FK_hrmo_output_model] FOREIGN KEY ([ref_output_model_guid]) REFERENCES [etg].[modules_models] ([key_guid]);
ALTER TABLE [etg].[http_routes_models] ADD CONSTRAINT [FK_hrmo_package] FOREIGN KEY ([ref_package_guid]) REFERENCES [dbo].[service_packages_manifest] ([key_guid]) ON DELETE CASCADE;
ALTER TABLE [etg].[http_routes_models] ADD CONSTRAINT [FK_hrmo_request] FOREIGN KEY ([ref_request_enum_guid]) REFERENCES [etg].[primitives_enums] ([key_guid]);
ALTER TABLE [etg].[http_routes_models] ADD CONSTRAINT [FK_hrmo_response] FOREIGN KEY ([ref_response_enum_guid]) REFERENCES [etg].[primitives_enums] ([key_guid]);
ALTER TABLE [etg].[http_routes_models] ADD CONSTRAINT [FK_hrmo_route] FOREIGN KEY ([ref_route_guid]) REFERENCES [etg].[http_routes] ([key_guid]);
ALTER TABLE [etg].[urn_domains_roles] ADD CONSTRAINT [FK_udr_domain] FOREIGN KEY ([ref_domain_guid]) REFERENCES [etg].[urn_domains] ([key_guid]);
ALTER TABLE [etg].[urn_domains_roles] ADD CONSTRAINT [FK_udr_package] FOREIGN KEY ([ref_package_guid]) REFERENCES [dbo].[service_packages_manifest] ([key_guid]) ON DELETE CASCADE;
ALTER TABLE [etg].[urn_domains_roles] ADD CONSTRAINT [FK_udr_role] FOREIGN KEY ([ref_role_guid]) REFERENCES [dbo].[service_security_roles] ([key_guid]);
ALTER TABLE [etg].[urn_domains] ADD CONSTRAINT [FK_ud_module] FOREIGN KEY ([ref_module_guid]) REFERENCES [etg].[modules] ([key_guid]);
ALTER TABLE [etg].[urn_domains] ADD CONSTRAINT [FK_ud_package] FOREIGN KEY ([ref_package_guid]) REFERENCES [dbo].[service_packages_manifest] ([key_guid]) ON DELETE CASCADE;
ALTER TABLE [dbo].[service_packages_manifest] ADD CONSTRAINT [FK_spm_package] FOREIGN KEY ([ref_package_guid]) REFERENCES [dbo].[service_packages_manifest] ([key_guid]);
ALTER TABLE [etg].[modules_functions] ADD CONSTRAINT [FK_mf_input_model] FOREIGN KEY ([ref_input_model_guid]) REFERENCES [etg].[modules_models] ([key_guid]);
ALTER TABLE [etg].[modules_functions] ADD CONSTRAINT [FK_mf_module] FOREIGN KEY ([ref_module_guid]) REFERENCES [etg].[modules] ([key_guid]);
ALTER TABLE [etg].[modules_functions] ADD CONSTRAINT [FK_mf_output_model] FOREIGN KEY ([ref_output_model_guid]) REFERENCES [etg].[modules_models] ([key_guid]);
ALTER TABLE [etg].[modules_functions] ADD CONSTRAINT [FK_mf_package] FOREIGN KEY ([ref_package_guid]) REFERENCES [dbo].[service_packages_manifest] ([key_guid]) ON DELETE CASCADE;
ALTER TABLE [etg].[components] ADD CONSTRAINT [FK_c_package] FOREIGN KEY ([ref_package_guid]) REFERENCES [dbo].[service_packages_manifest] ([key_guid]) ON DELETE CASCADE;
ALTER TABLE [dbo].[system_accounts_sessions] ADD CONSTRAINT [FK_sase_channel] FOREIGN KEY ([ref_channel_enum_guid]) REFERENCES [etg].[primitives_enums] ([key_guid]);
ALTER TABLE [dbo].[system_accounts_sessions] ADD CONSTRAINT [FK_sase_identity] FOREIGN KEY ([ref_identity_guid]) REFERENCES [dbo].[system_accounts_identities] ([key_guid]);
ALTER TABLE [dbo].[system_accounts_sessions] ADD CONSTRAINT [FK_sase_organization] FOREIGN KEY ([ref_organization_guid]) REFERENCES [dbo].[system_organizations] ([key_guid]);
ALTER TABLE [dbo].[system_accounts_sessions] ADD CONSTRAINT [FK_sase_package] FOREIGN KEY ([ref_package_guid]) REFERENCES [dbo].[service_packages_manifest] ([key_guid]) ON DELETE CASCADE;
ALTER TABLE [dbo].[system_accounts_sessions] ADD CONSTRAINT [FK_sase_user] FOREIGN KEY ([ref_user_guid]) REFERENCES [dbo].[system_accounts_users] ([key_guid]);
ALTER TABLE [dbo].[service_workflow_definitions] ADD CONSTRAINT [FK_swd_actor] FOREIGN KEY ([ref_actor_guid]) REFERENCES [dbo].[system_accounts_users] ([key_guid]);
ALTER TABLE [dbo].[service_workflow_definitions] ADD CONSTRAINT [FK_swd_disposition] FOREIGN KEY ([ref_disposition_enum_guid]) REFERENCES [etg].[primitives_enums] ([key_guid]);
ALTER TABLE [dbo].[service_workflow_definitions] ADD CONSTRAINT [FK_swd_package] FOREIGN KEY ([ref_package_guid]) REFERENCES [dbo].[service_packages_manifest] ([key_guid]) ON DELETE CASCADE;
ALTER TABLE [dbo].[system_discord_channels] ADD CONSTRAINT [FK_sdc_guild] FOREIGN KEY ([ref_guild_guid]) REFERENCES [dbo].[system_discord_guilds] ([key_guid]);
ALTER TABLE [dbo].[system_discord_channels] ADD CONSTRAINT [FK_sdc_package] FOREIGN KEY ([ref_package_guid]) REFERENCES [dbo].[service_packages_manifest] ([key_guid]) ON DELETE CASCADE;
ALTER TABLE [dbo].[system_discord_channels] ADD CONSTRAINT [FK_sdc_user] FOREIGN KEY ([ref_user_guid]) REFERENCES [dbo].[system_accounts_users] ([key_guid]);
ALTER TABLE [etg].[urn_functions] ADD CONSTRAINT [FK_uf_domain] FOREIGN KEY ([ref_domain_guid]) REFERENCES [etg].[urn_domains] ([key_guid]);
ALTER TABLE [etg].[urn_functions] ADD CONSTRAINT [FK_uf_module_function] FOREIGN KEY ([ref_module_function_guid]) REFERENCES [etg].[modules_functions] ([key_guid]);
ALTER TABLE [etg].[urn_functions] ADD CONSTRAINT [FK_uf_namespace] FOREIGN KEY ([ref_namespace_guid]) REFERENCES [etg].[urn_namespaces] ([key_guid]);
ALTER TABLE [etg].[urn_functions] ADD CONSTRAINT [FK_uf_package] FOREIGN KEY ([ref_package_guid]) REFERENCES [dbo].[service_packages_manifest] ([key_guid]) ON DELETE CASCADE;
ALTER TABLE [etg].[urn_functions] ADD CONSTRAINT [FK_uf_subdomain] FOREIGN KEY ([ref_subdomain_guid]) REFERENCES [etg].[urn_subdomains] ([key_guid]);
ALTER TABLE [dbo].[system_workflow_queue] ADD CONSTRAINT [FK_swq_context] FOREIGN KEY ([ref_context_guid]) REFERENCES [dbo].[system_security_contexts] ([key_guid]);
ALTER TABLE [dbo].[system_workflow_queue] ADD CONSTRAINT [FK_swq_definition] FOREIGN KEY ([ref_definition_guid]) REFERENCES [dbo].[service_workflow_definitions] ([key_guid]);
ALTER TABLE [dbo].[system_workflow_queue] ADD CONSTRAINT [FK_swq_disposition] FOREIGN KEY ([ref_disposition_enum_guid]) REFERENCES [etg].[primitives_enums] ([key_guid]);
ALTER TABLE [dbo].[system_workflow_queue] ADD CONSTRAINT [FK_swq_package] FOREIGN KEY ([ref_package_guid]) REFERENCES [dbo].[service_packages_manifest] ([key_guid]) ON DELETE CASCADE;
ALTER TABLE [dbo].[system_workflow_queue] ADD CONSTRAINT [FK_swq_principal] FOREIGN KEY ([ref_principal_guid]) REFERENCES [dbo].[system_accounts_users] ([key_guid]);
ALTER TABLE [dbo].[system_workflow_queue] ADD CONSTRAINT [FK_swq_status] FOREIGN KEY ([ref_status_enum_guid]) REFERENCES [etg].[primitives_enums] ([key_guid]);
ALTER TABLE [dbo].[service_security_roles] ADD CONSTRAINT [FK_ssr_package] FOREIGN KEY ([ref_package_guid]) REFERENCES [dbo].[service_packages_manifest] ([key_guid]) ON DELETE CASCADE;
ALTER TABLE [etg].[db_tables] ADD CONSTRAINT [FK_dt_package] FOREIGN KEY ([ref_package_guid]) REFERENCES [dbo].[service_packages_manifest] ([key_guid]) ON DELETE CASCADE;
ALTER TABLE [etg].[modules_models_fields] ADD CONSTRAINT [FK_mmf_model] FOREIGN KEY ([ref_model_guid]) REFERENCES [etg].[modules_models] ([key_guid]);
ALTER TABLE [etg].[modules_models_fields] ADD CONSTRAINT [FK_mmf_package] FOREIGN KEY ([ref_package_guid]) REFERENCES [dbo].[service_packages_manifest] ([key_guid]) ON DELETE CASCADE;
ALTER TABLE [etg].[modules_models_fields] ADD CONSTRAINT [FK_mmf_type] FOREIGN KEY ([ref_type_guid]) REFERENCES [etg].[primitives_types] ([key_guid]);
ALTER TABLE [etg].[modules_models_fields] ADD CONSTRAINT [FK_mmf_type_model] FOREIGN KEY ([ref_type_model_guid]) REFERENCES [etg].[modules_models] ([key_guid]);
ALTER TABLE [etg].[modules] ADD CONSTRAINT [FK_m_component] FOREIGN KEY ([ref_component_guid]) REFERENCES [etg].[components] ([key_guid]);
ALTER TABLE [etg].[modules] ADD CONSTRAINT [FK_m_package] FOREIGN KEY ([ref_package_guid]) REFERENCES [dbo].[service_packages_manifest] ([key_guid]) ON DELETE CASCADE;
ALTER TABLE [etg].[modules] ADD CONSTRAINT [FK_m_role] FOREIGN KEY ([ref_role_enum_guid]) REFERENCES [etg].[primitives_enums] ([key_guid]);
ALTER TABLE [etg].[db_procedures] ADD CONSTRAINT [FK_dp_package] FOREIGN KEY ([ref_package_guid]) REFERENCES [dbo].[service_packages_manifest] ([key_guid]) ON DELETE CASCADE;
ALTER TABLE [dbo].[service_hosts] ADD CONSTRAINT [FK_sh_entrypoint] FOREIGN KEY ([ref_entrypoint_guid]) REFERENCES [etg].[entrypoints] ([key_guid]);
ALTER TABLE [dbo].[service_hosts] ADD CONSTRAINT [FK_sh_package] FOREIGN KEY ([ref_package_guid]) REFERENCES [dbo].[service_packages_manifest] ([key_guid]) ON DELETE CASCADE;
ALTER TABLE [dbo].[service_hosts] ADD CONSTRAINT [FK_sh_status] FOREIGN KEY ([ref_status_enum_guid]) REFERENCES [etg].[primitives_enums] ([key_guid]);
ALTER TABLE [etg].[modules_dependencies] ADD CONSTRAINT [FK_md_dependency] FOREIGN KEY ([ref_dependency_guid]) REFERENCES [etg].[modules] ([key_guid]);
ALTER TABLE [etg].[modules_dependencies] ADD CONSTRAINT [FK_md_kind] FOREIGN KEY ([ref_kind_enum_guid]) REFERENCES [etg].[primitives_enums] ([key_guid]);
ALTER TABLE [etg].[modules_dependencies] ADD CONSTRAINT [FK_md_module] FOREIGN KEY ([ref_module_guid]) REFERENCES [etg].[modules] ([key_guid]);
ALTER TABLE [etg].[modules_dependencies] ADD CONSTRAINT [FK_md_package] FOREIGN KEY ([ref_package_guid]) REFERENCES [dbo].[service_packages_manifest] ([key_guid]) ON DELETE CASCADE;
ALTER TABLE [etg].[primitives_libraries_models] ADD CONSTRAINT [FK_plm_package] FOREIGN KEY ([ref_package_guid]) REFERENCES [dbo].[service_packages_manifest] ([key_guid]) ON DELETE CASCADE;
ALTER TABLE [etg].[urn_subdomains] ADD CONSTRAINT [FK_us_module] FOREIGN KEY ([ref_module_guid]) REFERENCES [etg].[modules] ([key_guid]);
ALTER TABLE [etg].[urn_subdomains] ADD CONSTRAINT [FK_us_package] FOREIGN KEY ([ref_package_guid]) REFERENCES [dbo].[service_packages_manifest] ([key_guid]) ON DELETE CASCADE;
ALTER TABLE [etg].[modules_models] ADD CONSTRAINT [FK_mm_package] FOREIGN KEY ([ref_package_guid]) REFERENCES [dbo].[service_packages_manifest] ([key_guid]) ON DELETE CASCADE;
ALTER TABLE [etg].[entrypoints] ADD CONSTRAINT [FK_e_engine] FOREIGN KEY ([ref_engine_enum_guid]) REFERENCES [etg].[primitives_enums] ([key_guid]);
ALTER TABLE [etg].[entrypoints] ADD CONSTRAINT [FK_e_module] FOREIGN KEY ([ref_module_guid]) REFERENCES [etg].[modules] ([key_guid]);
ALTER TABLE [etg].[entrypoints] ADD CONSTRAINT [FK_e_package] FOREIGN KEY ([ref_package_guid]) REFERENCES [dbo].[service_packages_manifest] ([key_guid]) ON DELETE CASCADE;
ALTER TABLE [dbo].[system_accounts_roles] ADD CONSTRAINT [FK_sar_granted_context] FOREIGN KEY ([ref_granted_context_guid]) REFERENCES [dbo].[system_security_contexts] ([key_guid]);
ALTER TABLE [dbo].[system_accounts_roles] ADD CONSTRAINT [FK_sar_package] FOREIGN KEY ([ref_package_guid]) REFERENCES [dbo].[service_packages_manifest] ([key_guid]) ON DELETE CASCADE;
ALTER TABLE [dbo].[system_accounts_roles] ADD CONSTRAINT [FK_sar_revoked_context] FOREIGN KEY ([ref_revoked_context_guid]) REFERENCES [dbo].[system_security_contexts] ([key_guid]);
ALTER TABLE [dbo].[system_accounts_roles] ADD CONSTRAINT [FK_sar_role] FOREIGN KEY ([ref_role_guid]) REFERENCES [dbo].[service_security_roles] ([key_guid]);
ALTER TABLE [dbo].[system_accounts_roles] ADD CONSTRAINT [FK_sar_user] FOREIGN KEY ([ref_user_guid]) REFERENCES [dbo].[system_accounts_users] ([key_guid]);
ALTER TABLE [dbo].[system_organizations] ADD CONSTRAINT [FK_so_kind] FOREIGN KEY ([ref_kind_enum_guid]) REFERENCES [etg].[primitives_enums] ([key_guid]);
ALTER TABLE [dbo].[system_organizations] ADD CONSTRAINT [FK_so_package] FOREIGN KEY ([ref_package_guid]) REFERENCES [dbo].[service_packages_manifest] ([key_guid]) ON DELETE CASCADE;
ALTER TABLE [dbo].[system_accounts_identities] ADD CONSTRAINT [FK_sai_package] FOREIGN KEY ([ref_package_guid]) REFERENCES [dbo].[service_packages_manifest] ([key_guid]) ON DELETE CASCADE;
ALTER TABLE [dbo].[system_accounts_identities] ADD CONSTRAINT [FK_sai_provider] FOREIGN KEY ([ref_provider_enum_guid]) REFERENCES [etg].[primitives_enums] ([key_guid]);
ALTER TABLE [dbo].[system_accounts_identities] ADD CONSTRAINT [FK_sai_user] FOREIGN KEY ([ref_user_guid]) REFERENCES [dbo].[system_accounts_users] ([key_guid]);
ALTER TABLE [etg].[urn_namespaces] ADD CONSTRAINT [FK_un_module] FOREIGN KEY ([ref_module_guid]) REFERENCES [etg].[modules] ([key_guid]);
ALTER TABLE [etg].[urn_namespaces] ADD CONSTRAINT [FK_un_package] FOREIGN KEY ([ref_package_guid]) REFERENCES [dbo].[service_packages_manifest] ([key_guid]) ON DELETE CASCADE;

-- Procedures
GO