-- Unity 0.3.8  9B97816C-1FF2-4567-BD3B-9C79150848DA
SET ANSI_NULLS ON;
SET QUOTED_IDENTIFIER ON;
SET XACT_ABORT ON;
GO

-- =====================================================================
-- 1. Consume the clean-install flag with the first administrator.
-- =====================================================================
IF NOT EXISTS (SELECT 1 FROM [etg].[db_operations] WHERE [key_guid] = '0DE819B3-6108-5807-871D-12E5F37F207D') INSERT INTO [etg].[db_operations] ([key_guid], [ref_package_guid], [ref_input_model_guid], [ref_output_model_guid], [pub_op], [pub_query_mssql], [pub_query_postgres], [pub_query_mysql], [pub_bootstrap_element], [pub_notes]) VALUES ('0DE819B3-6108-5807-871D-12E5F37F207D', 'F1954052-001D-5818-90DC-1953ADA7ABA1', '9530BDEF-4AFA-5FEF-9B80-46D99640B46F', '2FB34C4C-CF63-54FF-87EF-229DCD4EBDDC', N'db:system:accounts:administrator_claim:1', N'SET NOCOUNT ON; SET XACT_ABORT ON; DECLARE @seen TABLE ([key_guid] UNIQUEIDENTIFIER NOT NULL, [ref_user_guid] UNIQUEIDENTIFIER NOT NULL, [ref_kind_enum_guid] UNIQUEIDENTIFIER NOT NULL, [pub_email] NVARCHAR(256) NULL, [pub_display] NVARCHAR(128) NOT NULL, [ref_provider_enum_guid] UNIQUEIDENTIFIER NOT NULL, [pub_subject] UNIQUEIDENTIFIER NOT NULL, [pub_tenant] NVARCHAR(64) NULL, [ref_role_grant_guid] UNIQUEIDENTIFIER NOT NULL, [ref_role_guid] UNIQUEIDENTIFIER NOT NULL, [ref_entitlement_grant_guid] UNIQUEIDENTIFIER NOT NULL, [ref_entitlement_guid] UNIQUEIDENTIFIER NOT NULL, [ref_granted_context_guid] UNIQUEIDENTIFIER NOT NULL); INSERT INTO @seen ([key_guid], [ref_user_guid], [ref_kind_enum_guid], [pub_email], [pub_display], [ref_provider_enum_guid], [pub_subject], [pub_tenant], [ref_role_grant_guid], [ref_role_guid], [ref_entitlement_grant_guid], [ref_entitlement_guid], [ref_granted_context_guid]) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?); BEGIN TRY BEGIN TRANSACTION;
DELETE FROM [dbo].[service_system_configuration] WITH (UPDLOCK, HOLDLOCK)
WHERE [key_guid] = ''3071178F-F0A5-5C64-9458-C1C0738F4DD5'' AND [ref_package_guid] IS NULL
  AND [pub_key] COLLATE Latin1_General_100_BIN2 = N''TEMP_INIT_FLAG'' AND DATALENGTH([pub_key]) = 28
  AND [pub_value] = N''1'' AND DATALENGTH([pub_value]) = 2;
IF @@ROWCOUNT <> 1 THROW 50000, N''Initial claim unavailable'', 1;
IF EXISTS (SELECT 1 FROM [dbo].[system_accounts_users] AS [sau] WITH (UPDLOCK, HOLDLOCK) WHERE [sau].[key_guid] NOT IN (''858CC971-6916-5375-9122-A23E84EE9111'', ''E4B19422-B239-5B2F-833C-B56C9C718D44'', ''AB56CBF8-5223-5640-8B85-4CE7CD5F6334'') OR [sau].[ref_kind_enum_guid] = ''5D63A618-A1F3-5226-A6C8-4795E3395276'')
  OR EXISTS (SELECT 1 FROM [dbo].[system_accounts_identities] AS [sai] WITH (UPDLOCK, HOLDLOCK))
  OR EXISTS (SELECT 1 FROM [dbo].[service_packages_manifest] AS [spm] WITH (HOLDLOCK) WHERE [spm].[pub_is_sealed] = 0)
  OR NOT EXISTS (SELECT 1 FROM [dbo].[service_system_configuration] AS [ssc] WITH (HOLDLOCK)
                 WHERE [ssc].[key_guid] = ''518CD840-0D12-5601-84EF-87FA6FA0E67F''
                   AND [ssc].[ref_package_guid] = ''7E203E54-5538-5C0F-B6E5-D276DCD04C36''
                   AND [ssc].[pub_key] = N''database_version'' AND [ssc].[pub_value] = N''0.3.8'')
  OR (SELECT COUNT(*) FROM [dbo].[service_packages_manifest] AS [spm] WITH (HOLDLOCK)
      WHERE [spm].[key_guid] IN (''7E203E54-5538-5C0F-B6E5-D276DCD04C36'', ''F1954052-001D-5818-90DC-1953ADA7ABA1'', ''3051B31E-E885-52A0-A68A-2643EF82A8EC'') AND [spm].[pub_version] = N''0.3.8'') <> 3
  OR NOT EXISTS (SELECT 1 FROM @seen AS [s] WHERE [s].[ref_kind_enum_guid] = ''5D63A618-A1F3-5226-A6C8-4795E3395276'' AND [s].[ref_role_guid] = ''0CC79EA9-C590-5A1E-9038-75D264F5BEDC'' AND [s].[ref_granted_context_guid] = ''F271C2CE-CBB4-5A7F-B006-48FFFA2F3D59'')
  THROW 50000, N''Initial claim inconsistent'', 1;
 INSERT INTO [dbo].[system_accounts_users] ([key_guid], [ref_package_guid], [ref_kind_enum_guid], [pub_email], [pub_display], [pub_is_enabled]) SELECT [s].[ref_user_guid], NULL, [s].[ref_kind_enum_guid], [s].[pub_email], [s].[pub_display], 1 FROM @seen AS [s]; INSERT INTO [dbo].[system_accounts_identities] ([key_guid], [ref_package_guid], [ref_user_guid], [ref_provider_enum_guid], [pub_subject], [pub_tenant]) SELECT [s].[key_guid], NULL, [s].[ref_user_guid], [s].[ref_provider_enum_guid], [s].[pub_subject], [s].[pub_tenant] FROM @seen AS [s]; INSERT INTO [dbo].[system_accounts_roles] ([key_guid], [ref_package_guid], [ref_user_guid], [ref_role_guid], [ref_granted_context_guid], [pub_granted_on]) SELECT [s].[ref_role_grant_guid], NULL, [s].[ref_user_guid], [s].[ref_role_guid], [s].[ref_granted_context_guid], SYSDATETIMEOFFSET() FROM @seen AS [s]; INSERT INTO [dbo].[system_accounts_entitlements] ([key_guid], [ref_package_guid], [ref_user_guid], [ref_entitlement_guid], [ref_granted_context_guid], [pub_granted_on]) SELECT [s].[ref_entitlement_grant_guid], NULL, [s].[ref_user_guid], [s].[ref_entitlement_guid], [s].[ref_granted_context_guid], SYSDATETIMEOFFSET() FROM @seen AS [s]; COMMIT TRANSACTION; SET NOCOUNT OFF; END TRY BEGIN CATCH IF @@TRANCOUNT > 0 ROLLBACK TRANSACTION; SET NOCOUNT OFF; THROW; END CATCH; SELECT [s].[ref_user_guid] AS [key_guid] FROM @seen AS [s] FOR JSON PATH, WITHOUT_ARRAY_WRAPPER', NULL, NULL, 0, N'Installer-only first account. Consume one pending flag with the account, identity, global role and first entitlement. Failure rolls back all five writes.');
GO

-- =====================================================================
-- 2. Operational logging.
-- =====================================================================
UPDATE [etg].[components] SET [pub_notes] = N'Sanitize console and independent Uvicorn output at process entry, including isolated Setup. Forward sanitized log lines through the Gateway in live mode. Never include untrusted payloads in diagnostics.', [priv_modified_on] = SYSDATETIMEOFFSET() WHERE [key_guid] = '37C44501-EF30-577A-87EB-495357802A46';
UPDATE [dbo].[service_packages_manifest] SET [pub_version] = N'0.3.8', [priv_modified_on] = SYSDATETIMEOFFSET() WHERE [key_guid] = 'F1954052-001D-5818-90DC-1953ADA7ABA1';
GO
