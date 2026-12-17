INSERT INTO [dbo].[system_accounts_entitlements]
  ([key_guid], [ref_package_guid], [ref_user_guid], [ref_entitlement_guid], [ref_granted_context_guid], [pub_granted_on])
SELECT
  NEWID(), NULL, [sau].[key_guid], [sse].[key_guid], [ssco].[key_guid], SYSDATETIMEOFFSET()
FROM [dbo].[system_accounts_users] AS [sau]
JOIN [dbo].[system_accounts_roles] AS [sar] ON [sar].[ref_user_guid] = [sau].[key_guid] AND [sar].[pub_revoked_on] IS NULL
JOIN [dbo].[service_security_roles] AS [ssr] ON [ssr].[key_guid] = [sar].[ref_role_guid] AND [ssr].[pub_name] = N'ROLE_GLOBAL_ADMIN'
JOIN [etg].[primitives_enums] AS [pe] ON [pe].[key_guid] = [sau].[ref_kind_enum_guid] AND [pe].[pub_name] = N'INTERACTIVE'
JOIN [dbo].[service_security_entitlements] AS [sse] ON [sse].[pub_name] = N'ENTITLEMENT_MEMORY'
JOIN [dbo].[system_security_contexts] AS [ssco] ON [ssco].[key_guid] = 'F271C2CE-CBB4-5A7F-B006-48FFFA2F3D59'
WHERE NOT EXISTS (SELECT 1 FROM [dbo].[system_accounts_entitlements] AS [sae] WHERE [sae].[ref_user_guid] = [sau].[key_guid] AND [sae].[ref_entitlement_guid] = [sse].[key_guid] AND [sae].[pub_revoked_on] IS NULL);
