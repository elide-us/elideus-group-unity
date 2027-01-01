-- v0.3.9_memory.sql: 0.3.8 -> 0.3.9. Notes: TheOracleMCP entry C64BFE09-EBD6-4D4A-9B63-4ADAAAE2631F.
SET ANSI_NULLS ON;
GO
SET QUOTED_IDENTIFIER ON;
GO

-- =====================================================================
-- Batch 1: contradictions are entries of their own kind: the table and its two enum types go
-- =====================================================================
IF OBJECT_ID(N'dbo.agent_memory_contradictions', N'U') IS NOT NULL DROP TABLE [dbo].[agent_memory_contradictions];
DELETE FROM [etg].[db_indexes_columns] WHERE [key_guid] = 'A0E5EDE1-2E9B-5770-94DA-10CBCEE1EFCD';
DELETE FROM [etg].[db_indexes_columns] WHERE [key_guid] = 'D3C05F4F-63A3-5B63-B905-675B15BCA4E2';
DELETE FROM [etg].[db_indexes_columns] WHERE [key_guid] = '3529E42F-881D-56E8-89F3-A469B8BE07A3';
DELETE FROM [etg].[db_indexes] WHERE [key_guid] = 'C46FF604-6005-57D2-B978-44DADDC30D1E';
DELETE FROM [etg].[db_indexes] WHERE [key_guid] = '9D67201B-30CC-5215-B336-637AC52BDDE3';
DELETE FROM [etg].[db_indexes] WHERE [key_guid] = 'A7F2766B-B11A-528F-A4E6-74851FE1ADCE';
DELETE FROM [etg].[db_constraints_columns] WHERE [key_guid] = 'C400A218-D213-5668-B550-03BE306D97E7';
DELETE FROM [etg].[db_constraints_columns] WHERE [key_guid] = '3BCDF405-10DE-5799-B5F0-426A279563B1';
DELETE FROM [etg].[db_constraints_columns] WHERE [key_guid] = '426D78BF-10E2-5D36-9BDC-49BA6BCFCCB3';
DELETE FROM [etg].[db_constraints_columns] WHERE [key_guid] = '5D12AB8B-E7D8-5116-9E78-ADCA60C45B5C';
DELETE FROM [etg].[db_constraints_columns] WHERE [key_guid] = 'E76A88CC-B3A5-5D75-8C1E-C9DF859BE266';
DELETE FROM [etg].[db_constraints_columns] WHERE [key_guid] = '17D8486C-562B-54A4-8C87-FDDAC4B6576A';
DELETE FROM [etg].[db_constraints] WHERE [key_guid] = 'E2599CBF-0014-5DFC-B754-0CEE3890F6AB';
DELETE FROM [etg].[db_constraints] WHERE [key_guid] = '31382ADD-183D-5E57-BFF7-0D618906BB00';
DELETE FROM [etg].[db_constraints] WHERE [key_guid] = '3BA35D1B-00C2-5B3D-8F83-1BEDD9F552E4';
DELETE FROM [etg].[db_constraints] WHERE [key_guid] = '6D1DDCB7-0D6A-5759-A1BE-6A00CD9E5BD8';
DELETE FROM [etg].[db_constraints] WHERE [key_guid] = '65F04062-A833-5862-934E-9373C94CF4D2';
DELETE FROM [etg].[db_constraints] WHERE [key_guid] = '549DC746-FC36-5901-9734-BA0D846BFC1F';
DELETE FROM [etg].[db_columns] WHERE [key_guid] = 'E7566D42-B252-59E6-99B8-B0ECACC2A3BE';
DELETE FROM [etg].[db_columns] WHERE [key_guid] = 'B70EBE4C-4B28-5EA9-8DE1-AB0D079528A4';
DELETE FROM [etg].[db_columns] WHERE [key_guid] = '1077E84A-8B32-57CD-AC3F-87E035050002';
DELETE FROM [etg].[db_columns] WHERE [key_guid] = '053BA885-BD4E-545C-B0DB-45BA1FB9F4DD';
DELETE FROM [etg].[db_columns] WHERE [key_guid] = 'DC201F3B-C3C2-57CC-ABA1-695D1DC5D95B';
DELETE FROM [etg].[db_columns] WHERE [key_guid] = 'FB0C8736-0957-59D9-8450-FD92EAC00679';
DELETE FROM [etg].[db_columns] WHERE [key_guid] = '4C275799-9E8D-503B-BE58-8A16309FCBB8';
DELETE FROM [etg].[db_columns] WHERE [key_guid] = '974B8B91-AC62-5FE5-9813-F6202DBBDC22';
DELETE FROM [etg].[db_columns] WHERE [key_guid] = '092E628A-6994-5305-8E5C-2936528373B7';
DELETE FROM [etg].[db_columns] WHERE [key_guid] = '39B9DFE0-9085-5CB4-B98C-B5BA09CB9BD3';
DELETE FROM [etg].[db_columns] WHERE [key_guid] = '7C71A9B8-4DF9-5CBF-9367-3DC455D99B5F';
DELETE FROM [etg].[db_columns] WHERE [key_guid] = 'A5C00D23-AFA6-5D28-BC18-5B6646D10593';
DELETE FROM [etg].[db_columns] WHERE [key_guid] = '4DB1FA98-0647-5F63-BEE7-0387FF9E432F';
DELETE FROM [etg].[db_columns] WHERE [key_guid] = '5D6D563E-D616-5F73-A36B-FABC348B7564';
DELETE FROM [etg].[db_tables] WHERE [key_guid] = '73E6E072-B028-5330-A6F5-CC2ED4E6D094';
DELETE FROM [etg].[primitives_enums] WHERE [key_guid] = 'A250ECDA-C756-5656-9D98-13E599CEEEF5';
DELETE FROM [etg].[primitives_enums] WHERE [key_guid] = '6738B3A9-D896-5787-8C57-50427F9DDC1A';
DELETE FROM [etg].[primitives_enums_types] WHERE [key_guid] = '591FFB7D-AC6A-51B2-A9C4-3AF7F830B070';
DELETE FROM [etg].[primitives_enums] WHERE [key_guid] = '9BDF59A2-BDC9-51B1-937E-06674958C8C6';
DELETE FROM [etg].[primitives_enums] WHERE [key_guid] = 'D85A8442-FE0A-5465-AE4D-3D8661D88C10';
DELETE FROM [etg].[primitives_enums] WHERE [key_guid] = 'A360C102-6EA8-545A-88BB-56745C628EFE';
DELETE FROM [etg].[primitives_enums] WHERE [key_guid] = 'E199221C-5AAF-5C63-A794-64BD70980529';
DELETE FROM [etg].[primitives_enums] WHERE [key_guid] = 'ECC93919-E233-5E60-BD5B-933BA19F420E';
DELETE FROM [etg].[primitives_enums] WHERE [key_guid] = 'EABD3F91-B914-5C42-B2B5-99ECB6692F33';
DELETE FROM [etg].[primitives_enums_types] WHERE [key_guid] = 'EF58FBC3-8CEB-58EB-B0B1-71754C3A35B4';
GO

-- =====================================================================
-- Batch 2: the new enum types: what a name is to a definition, and the format of a document
-- =====================================================================
IF NOT EXISTS (SELECT 1 FROM [etg].[primitives_enums_types] WHERE [key_guid] = 'DB51DB38-B1F8-53B3-8D57-FBD1C0A46D97') INSERT INTO [etg].[primitives_enums_types] ([key_guid], [ref_package_guid], [pub_name], [pub_notes]) VALUES ('DB51DB38-B1F8-53B3-8D57-FBD1C0A46D97', 'BF377AF7-BF95-5EE7-863D-84FA4669959B', N'memory_alias_kind', N'What a name is to the definition it finds.');
IF NOT EXISTS (SELECT 1 FROM [etg].[primitives_enums] WHERE [key_guid] = 'B93CC397-1590-59C5-83C6-D00B5620E64C') INSERT INTO [etg].[primitives_enums] ([key_guid], [ref_package_guid], [ref_enum_type_guid], [pub_name], [pub_value], [pub_notes]) VALUES ('B93CC397-1590-59C5-83C6-D00B5620E64C', 'BF377AF7-BF95-5EE7-863D-84FA4669959B', 'DB51DB38-B1F8-53B3-8D57-FBD1C0A46D97', N'TERM', 1, N'The word itself, without its qualifier.');
IF NOT EXISTS (SELECT 1 FROM [etg].[primitives_enums] WHERE [key_guid] = 'A75BBA87-8103-5610-AE10-D1CF99C2E8F6') INSERT INTO [etg].[primitives_enums] ([key_guid], [ref_package_guid], [ref_enum_type_guid], [pub_name], [pub_value], [pub_notes]) VALUES ('A75BBA87-8103-5610-AE10-D1CF99C2E8F6', 'BF377AF7-BF95-5EE7-863D-84FA4669959B', 'DB51DB38-B1F8-53B3-8D57-FBD1C0A46D97', N'ALIAS', 2, N'Another name in use for the same thing.');
IF NOT EXISTS (SELECT 1 FROM [etg].[primitives_enums] WHERE [key_guid] = '51767FB9-A815-57FF-A625-F777CEDF8830') INSERT INTO [etg].[primitives_enums] ([key_guid], [ref_package_guid], [ref_enum_type_guid], [pub_name], [pub_value], [pub_notes]) VALUES ('51767FB9-A815-57FF-A625-F777CEDF8830', 'BF377AF7-BF95-5EE7-863D-84FA4669959B', 'DB51DB38-B1F8-53B3-8D57-FBD1C0A46D97', N'FORMER_NAME', 3, N'What it was called before a rename.');
IF NOT EXISTS (SELECT 1 FROM [etg].[primitives_enums] WHERE [key_guid] = '9DC9B989-A83B-54E2-A6D7-74F0045A6195') INSERT INTO [etg].[primitives_enums] ([key_guid], [ref_package_guid], [ref_enum_type_guid], [pub_name], [pub_value], [pub_notes]) VALUES ('9DC9B989-A83B-54E2-A6D7-74F0045A6195', 'BF377AF7-BF95-5EE7-863D-84FA4669959B', 'DB51DB38-B1F8-53B3-8D57-FBD1C0A46D97', N'MISSPEAK', 4, N'A word said for it that was never its name.');
IF NOT EXISTS (SELECT 1 FROM [etg].[primitives_enums_types] WHERE [key_guid] = 'A357F434-B652-5219-866E-15314E6DDD71') INSERT INTO [etg].[primitives_enums_types] ([key_guid], [ref_package_guid], [pub_name], [pub_notes]) VALUES ('A357F434-B652-5219-866E-15314E6DDD71', 'BF377AF7-BF95-5EE7-863D-84FA4669959B', N'memory_document_format', N'The format of a stored document.');
IF NOT EXISTS (SELECT 1 FROM [etg].[primitives_enums] WHERE [key_guid] = '2F9F692C-2AA8-55A8-8541-A42E9998D45A') INSERT INTO [etg].[primitives_enums] ([key_guid], [ref_package_guid], [ref_enum_type_guid], [pub_name], [pub_value], [pub_notes]) VALUES ('2F9F692C-2AA8-55A8-8541-A42E9998D45A', 'BF377AF7-BF95-5EE7-863D-84FA4669959B', 'A357F434-B652-5219-866E-15314E6DDD71', N'MARKDOWN', 1, N'Markdown text.');
IF NOT EXISTS (SELECT 1 FROM [etg].[primitives_enums] WHERE [key_guid] = '2BAC15F9-2AC0-55DC-91BD-48398FA80937') INSERT INTO [etg].[primitives_enums] ([key_guid], [ref_package_guid], [ref_enum_type_guid], [pub_name], [pub_value], [pub_notes]) VALUES ('2BAC15F9-2AC0-55DC-91BD-48398FA80937', 'BF377AF7-BF95-5EE7-863D-84FA4669959B', '723BE7C9-9D6F-51AD-AEEF-802EFC16891A', N'DEFINITION', 14, N'What a term means: one sense an entry.');
GO

-- =====================================================================
-- Batch 3: a document belongs to an organization and names its format; it is always the whole text
-- =====================================================================
IF COL_LENGTH(N'dbo.agent_memory_documents', N'ref_organization_guid') IS NULL ALTER TABLE [dbo].[agent_memory_documents] ADD [ref_organization_guid] UNIQUEIDENTIFIER NULL;
IF COL_LENGTH(N'dbo.agent_memory_documents', N'ref_format_enum_guid') IS NULL ALTER TABLE [dbo].[agent_memory_documents] ADD [ref_format_enum_guid] UNIQUEIDENTIFIER NULL;
IF OBJECT_ID(N'dbo.FK_amd_fidelity') IS NOT NULL ALTER TABLE [dbo].[agent_memory_documents] DROP CONSTRAINT [FK_amd_fidelity];
GO
IF EXISTS (SELECT 1 FROM [dbo].[agent_memory_entries_documents] AS [amed] JOIN [dbo].[agent_memory_entries] AS [ame] ON [ame].[key_guid] = [amed].[ref_entry_guid] GROUP BY [amed].[ref_document_guid] HAVING COUNT(DISTINCT [ame].[ref_organization_guid]) > 1) THROW 50000, N'v0.3.9: a document backs entries of more than one organization', 1;
UPDATE [amd] SET [amd].[ref_organization_guid] = (SELECT TOP (1) [ame].[ref_organization_guid] FROM [dbo].[agent_memory_entries_documents] AS [amed] JOIN [dbo].[agent_memory_entries] AS [ame] ON [ame].[key_guid] = [amed].[ref_entry_guid] WHERE [amed].[ref_document_guid] = [amd].[key_guid]), [amd].[priv_modified_on] = SYSDATETIMEOFFSET() FROM [dbo].[agent_memory_documents] AS [amd] WHERE [amd].[ref_organization_guid] IS NULL;
IF EXISTS (SELECT 1 FROM [dbo].[agent_memory_documents] WHERE [ref_organization_guid] IS NULL) THROW 50000, N'v0.3.9: a document backs no entry, so it has no organization', 1;
IF COL_LENGTH(N'dbo.agent_memory_documents', N'pub_format') IS NOT NULL EXEC(N'UPDATE [dbo].[agent_memory_documents] SET [ref_format_enum_guid] = ''2F9F692C-2AA8-55A8-8541-A42E9998D45A'', [priv_modified_on] = SYSDATETIMEOFFSET() WHERE [ref_format_enum_guid] IS NULL AND LOWER([pub_format]) = N''markdown'';');
IF EXISTS (SELECT 1 FROM [dbo].[agent_memory_documents] WHERE [ref_format_enum_guid] IS NULL) THROW 50000, N'v0.3.9: a document has a format that is not markdown', 1;
GO

-- =====================================================================
-- Batch 4: the documents table as the graph declares it
-- =====================================================================
DELETE FROM [etg].[db_constraints_columns] WHERE [key_guid] = '0E0094A5-6238-5585-8ED4-C3A820645B48';
DELETE FROM [etg].[db_constraints] WHERE [key_guid] = 'AF815854-9F91-5376-B14C-5CE59E8D0A63';
DELETE FROM [etg].[db_constraints_columns] WHERE [key_guid] = 'D8B3F4F4-8AA0-522C-B649-1965504B8599';
DELETE FROM [etg].[db_constraints] WHERE [key_guid] = '0F19F218-49E2-557F-8EC8-0976B0B18B63';
DELETE FROM [etg].[db_columns] WHERE [key_guid] = 'DFABD756-0039-5E98-A428-D4CB7AC7645D';
DELETE FROM [etg].[db_columns] WHERE [key_guid] = '48C17A35-2416-5708-B243-428F335E2745';
DELETE FROM [etg].[primitives_enums] WHERE [key_guid] = '455B666C-50F5-510C-AC28-1A0CD6E95ABB';
DELETE FROM [etg].[primitives_enums] WHERE [key_guid] = 'C209D790-FC6C-5EA5-873B-4439E1641AF4';
DELETE FROM [etg].[primitives_enums] WHERE [key_guid] = '8BCC6858-DBF1-56BF-A711-EF9FD13F218C';
DELETE FROM [etg].[primitives_enums_types] WHERE [key_guid] = '73B638C3-B0CC-55DE-B9D0-B6FA771ECEC3';
UPDATE [etg].[db_columns] SET [pub_ordinal] = -5, [priv_modified_on] = SYSDATETIMEOFFSET() WHERE [key_guid] = '27D246E4-7793-592F-BCC1-EB5030859C1A';
UPDATE [etg].[db_columns] SET [pub_ordinal] = -6, [priv_modified_on] = SYSDATETIMEOFFSET() WHERE [key_guid] = 'F7A66D07-F66C-53CA-B711-131AD31355F2';
UPDATE [etg].[db_columns] SET [pub_ordinal] = -7, [priv_modified_on] = SYSDATETIMEOFFSET() WHERE [key_guid] = 'D9D205B6-4EDE-58B4-AA7C-39FC3F6B5B02';
UPDATE [etg].[db_columns] SET [pub_ordinal] = -8, [priv_modified_on] = SYSDATETIMEOFFSET() WHERE [key_guid] = '3F711A5D-6035-5D9F-9E5A-0E2EB351C1F8';
IF NOT EXISTS (SELECT 1 FROM [etg].[db_columns] WHERE [key_guid] = '01DEED70-18A8-5A47-98DD-2AA41C8C5ED8') INSERT INTO [etg].[db_columns] ([key_guid], [ref_package_guid], [ref_table_guid], [ref_type_guid], [pub_name], [pub_ordinal], [pub_is_nullable], [pub_default_value], [pub_max_length], [pub_exclude_element]) VALUES ('01DEED70-18A8-5A47-98DD-2AA41C8C5ED8', 'BF377AF7-BF95-5EE7-863D-84FA4669959B', 'D01570B8-05C5-5C35-ADB1-9EA864319C4A', '1BDC1401-59AB-5FE2-9611-A29BBADB5DFF', N'ref_organization_guid', 3, 0, NULL, NULL, 0);
IF NOT EXISTS (SELECT 1 FROM [etg].[db_columns] WHERE [key_guid] = 'E07EF690-C64F-5510-9AF7-4A4C5735D6C4') INSERT INTO [etg].[db_columns] ([key_guid], [ref_package_guid], [ref_table_guid], [ref_type_guid], [pub_name], [pub_ordinal], [pub_is_nullable], [pub_default_value], [pub_max_length], [pub_exclude_element]) VALUES ('E07EF690-C64F-5510-9AF7-4A4C5735D6C4', 'BF377AF7-BF95-5EE7-863D-84FA4669959B', 'D01570B8-05C5-5C35-ADB1-9EA864319C4A', '1BDC1401-59AB-5FE2-9611-A29BBADB5DFF', N'ref_format_enum_guid', 4, 0, NULL, NULL, 0);
UPDATE [etg].[db_columns] SET [pub_ordinal] = 5, [priv_modified_on] = SYSDATETIMEOFFSET() WHERE [key_guid] = '27D246E4-7793-592F-BCC1-EB5030859C1A';
UPDATE [etg].[db_columns] SET [pub_ordinal] = 6, [priv_modified_on] = SYSDATETIMEOFFSET() WHERE [key_guid] = 'F7A66D07-F66C-53CA-B711-131AD31355F2';
UPDATE [etg].[db_columns] SET [pub_ordinal] = 7, [priv_modified_on] = SYSDATETIMEOFFSET() WHERE [key_guid] = 'D9D205B6-4EDE-58B4-AA7C-39FC3F6B5B02';
UPDATE [etg].[db_columns] SET [pub_ordinal] = 8, [priv_modified_on] = SYSDATETIMEOFFSET() WHERE [key_guid] = '3F711A5D-6035-5D9F-9E5A-0E2EB351C1F8';
IF NOT EXISTS (SELECT 1 FROM [etg].[db_constraints] WHERE [key_guid] = '873D2252-859B-5167-961D-E07C63AE0856') INSERT INTO [etg].[db_constraints] ([key_guid], [ref_package_guid], [ref_table_guid], [ref_kind_enum_guid], [ref_referenced_table_guid], [pub_name], [pub_expression], [pub_is_clustered], [pub_delete_disposition]) VALUES ('873D2252-859B-5167-961D-E07C63AE0856', 'BF377AF7-BF95-5EE7-863D-84FA4669959B', 'D01570B8-05C5-5C35-ADB1-9EA864319C4A', '98DE9563-BBE5-5C69-A82A-CAC5A1D9B897', '11C09E3D-4857-5B1C-AC34-FC95B4D42AC9', N'FK_amd_organization', NULL, 0, 0);
IF NOT EXISTS (SELECT 1 FROM [etg].[db_constraints_columns] WHERE [key_guid] = '5D16FD77-8767-5DE5-AAD1-C063AA126462') INSERT INTO [etg].[db_constraints_columns] ([key_guid], [ref_package_guid], [ref_constraint_guid], [ref_column_guid], [ref_referenced_column_guid], [pub_ordinal]) VALUES ('5D16FD77-8767-5DE5-AAD1-C063AA126462', 'BF377AF7-BF95-5EE7-863D-84FA4669959B', '873D2252-859B-5167-961D-E07C63AE0856', '01DEED70-18A8-5A47-98DD-2AA41C8C5ED8', 'D557E856-710A-52AD-810B-77E85A704658', 1);
IF NOT EXISTS (SELECT 1 FROM [etg].[db_constraints] WHERE [key_guid] = 'C2CE088C-A0FC-5671-930A-3821230468AB') INSERT INTO [etg].[db_constraints] ([key_guid], [ref_package_guid], [ref_table_guid], [ref_kind_enum_guid], [ref_referenced_table_guid], [pub_name], [pub_expression], [pub_is_clustered], [pub_delete_disposition]) VALUES ('C2CE088C-A0FC-5671-930A-3821230468AB', 'BF377AF7-BF95-5EE7-863D-84FA4669959B', 'D01570B8-05C5-5C35-ADB1-9EA864319C4A', '98DE9563-BBE5-5C69-A82A-CAC5A1D9B897', 'AF259923-7439-5FC1-8244-4525019FFE46', N'FK_amd_format', NULL, 0, 0);
IF NOT EXISTS (SELECT 1 FROM [etg].[db_constraints_columns] WHERE [key_guid] = 'FE758961-731E-5E70-91CB-738DE3B4D8AF') INSERT INTO [etg].[db_constraints_columns] ([key_guid], [ref_package_guid], [ref_constraint_guid], [ref_column_guid], [ref_referenced_column_guid], [pub_ordinal]) VALUES ('FE758961-731E-5E70-91CB-738DE3B4D8AF', 'BF377AF7-BF95-5EE7-863D-84FA4669959B', 'C2CE088C-A0FC-5671-930A-3821230468AB', 'E07EF690-C64F-5510-9AF7-4A4C5735D6C4', 'E1DA7637-D537-5946-AC1F-AC15B852BD78', 1);
IF NOT EXISTS (SELECT 1 FROM [etg].[db_constraints] WHERE [key_guid] = '167BEB5A-9210-54EB-A6F6-8F599461FF6C') INSERT INTO [etg].[db_constraints] ([key_guid], [ref_package_guid], [ref_table_guid], [ref_kind_enum_guid], [ref_referenced_table_guid], [pub_name], [pub_expression], [pub_is_clustered], [pub_delete_disposition]) VALUES ('167BEB5A-9210-54EB-A6F6-8F599461FF6C', 'BF377AF7-BF95-5EE7-863D-84FA4669959B', 'D01570B8-05C5-5C35-ADB1-9EA864319C4A', '7BEB7DFF-B25E-5437-B9D3-94FE6243812F', NULL, N'UQ_amd_organization_content_hash', NULL, 0, NULL);
IF NOT EXISTS (SELECT 1 FROM [etg].[db_constraints_columns] WHERE [key_guid] = 'F66F9049-A167-534B-B76D-598281E79976') INSERT INTO [etg].[db_constraints_columns] ([key_guid], [ref_package_guid], [ref_constraint_guid], [ref_column_guid], [ref_referenced_column_guid], [pub_ordinal]) VALUES ('F66F9049-A167-534B-B76D-598281E79976', 'BF377AF7-BF95-5EE7-863D-84FA4669959B', '167BEB5A-9210-54EB-A6F6-8F599461FF6C', '01DEED70-18A8-5A47-98DD-2AA41C8C5ED8', NULL, 1);
IF NOT EXISTS (SELECT 1 FROM [etg].[db_constraints_columns] WHERE [key_guid] = '59D1E72B-E09E-58FC-BA07-5CB553D20DFE') INSERT INTO [etg].[db_constraints_columns] ([key_guid], [ref_package_guid], [ref_constraint_guid], [ref_column_guid], [ref_referenced_column_guid], [pub_ordinal]) VALUES ('59D1E72B-E09E-58FC-BA07-5CB553D20DFE', 'BF377AF7-BF95-5EE7-863D-84FA4669959B', '167BEB5A-9210-54EB-A6F6-8F599461FF6C', '90807F3B-6F17-5A44-B9C3-E58E2A7F9847', NULL, 2);
GO

-- =====================================================================
-- Batch 5: the aliases table as the graph declares it: a name of a definition, inside an organization
-- =====================================================================
IF EXISTS (SELECT 1 FROM [dbo].[agent_memory_aliases]) THROW 50000, N'v0.3.9: agent_memory_aliases holds rows; they have no organization or kind to take', 1;
DELETE FROM [etg].[db_indexes_columns] WHERE [key_guid] = '490D4610-ECE2-50A3-ABF2-DC74068DA41E';
DELETE FROM [etg].[db_indexes_columns] WHERE [key_guid] = '375BABA0-AC57-583E-AADF-EAE1CC0B7925';
DELETE FROM [etg].[db_indexes] WHERE [key_guid] = '0D0348EF-3020-5E24-BB76-745026F2FF19';
DELETE FROM [etg].[db_columns] WHERE [key_guid] = 'C106E09B-FFAE-5A15-A92D-EF5ADE36E8B7';
DELETE FROM [etg].[db_columns] WHERE [key_guid] = '1F6F2CAD-3874-5847-8AFC-6C5F0FB09953';
UPDATE [etg].[db_columns] SET [pub_ordinal] = -4, [priv_modified_on] = SYSDATETIMEOFFSET() WHERE [key_guid] = '42FC180E-EB0C-51BC-9F95-C3BF86A4ACEA';
UPDATE [etg].[db_columns] SET [pub_ordinal] = -6, [priv_modified_on] = SYSDATETIMEOFFSET() WHERE [key_guid] = '37B1540F-D012-5DA7-BB78-2B7C6E40A713';
IF NOT EXISTS (SELECT 1 FROM [etg].[db_columns] WHERE [key_guid] = 'E4C5B4F5-C8AC-5992-AA58-6E3105B4FE9B') INSERT INTO [etg].[db_columns] ([key_guid], [ref_package_guid], [ref_table_guid], [ref_type_guid], [pub_name], [pub_ordinal], [pub_is_nullable], [pub_default_value], [pub_max_length], [pub_exclude_element]) VALUES ('E4C5B4F5-C8AC-5992-AA58-6E3105B4FE9B', 'BF377AF7-BF95-5EE7-863D-84FA4669959B', '48E28817-340F-5882-B224-E65FD7D0E237', '1BDC1401-59AB-5FE2-9611-A29BBADB5DFF', N'ref_organization_guid', 3, 0, NULL, NULL, 0);
IF NOT EXISTS (SELECT 1 FROM [etg].[db_columns] WHERE [key_guid] = '7F8C96FF-A6E0-52DB-85B6-B904466F93C6') INSERT INTO [etg].[db_columns] ([key_guid], [ref_package_guid], [ref_table_guid], [ref_type_guid], [pub_name], [pub_ordinal], [pub_is_nullable], [pub_default_value], [pub_max_length], [pub_exclude_element]) VALUES ('7F8C96FF-A6E0-52DB-85B6-B904466F93C6', 'BF377AF7-BF95-5EE7-863D-84FA4669959B', '48E28817-340F-5882-B224-E65FD7D0E237', '1BDC1401-59AB-5FE2-9611-A29BBADB5DFF', N'ref_kind_enum_guid', 5, 0, NULL, NULL, 0);
UPDATE [etg].[db_columns] SET [pub_ordinal] = 4, [priv_modified_on] = SYSDATETIMEOFFSET() WHERE [key_guid] = '42FC180E-EB0C-51BC-9F95-C3BF86A4ACEA';
UPDATE [etg].[db_columns] SET [pub_ordinal] = 6, [priv_modified_on] = SYSDATETIMEOFFSET() WHERE [key_guid] = '37B1540F-D012-5DA7-BB78-2B7C6E40A713';
IF NOT EXISTS (SELECT 1 FROM [etg].[db_constraints] WHERE [key_guid] = 'E7D4581C-B801-5A35-99C9-70109CCDEA4F') INSERT INTO [etg].[db_constraints] ([key_guid], [ref_package_guid], [ref_table_guid], [ref_kind_enum_guid], [ref_referenced_table_guid], [pub_name], [pub_expression], [pub_is_clustered], [pub_delete_disposition]) VALUES ('E7D4581C-B801-5A35-99C9-70109CCDEA4F', 'BF377AF7-BF95-5EE7-863D-84FA4669959B', '48E28817-340F-5882-B224-E65FD7D0E237', '98DE9563-BBE5-5C69-A82A-CAC5A1D9B897', '11C09E3D-4857-5B1C-AC34-FC95B4D42AC9', N'FK_ama_organization', NULL, 0, 0);
IF NOT EXISTS (SELECT 1 FROM [etg].[db_constraints_columns] WHERE [key_guid] = 'C316C3AF-5DE5-5033-A5A8-D913172C5A0B') INSERT INTO [etg].[db_constraints_columns] ([key_guid], [ref_package_guid], [ref_constraint_guid], [ref_column_guid], [ref_referenced_column_guid], [pub_ordinal]) VALUES ('C316C3AF-5DE5-5033-A5A8-D913172C5A0B', 'BF377AF7-BF95-5EE7-863D-84FA4669959B', 'E7D4581C-B801-5A35-99C9-70109CCDEA4F', 'E4C5B4F5-C8AC-5992-AA58-6E3105B4FE9B', 'D557E856-710A-52AD-810B-77E85A704658', 1);
IF NOT EXISTS (SELECT 1 FROM [etg].[db_constraints] WHERE [key_guid] = '26E725B3-0C6B-582A-BBBC-591D01650248') INSERT INTO [etg].[db_constraints] ([key_guid], [ref_package_guid], [ref_table_guid], [ref_kind_enum_guid], [ref_referenced_table_guid], [pub_name], [pub_expression], [pub_is_clustered], [pub_delete_disposition]) VALUES ('26E725B3-0C6B-582A-BBBC-591D01650248', 'BF377AF7-BF95-5EE7-863D-84FA4669959B', '48E28817-340F-5882-B224-E65FD7D0E237', '98DE9563-BBE5-5C69-A82A-CAC5A1D9B897', 'AF259923-7439-5FC1-8244-4525019FFE46', N'FK_ama_kind', NULL, 0, 0);
IF NOT EXISTS (SELECT 1 FROM [etg].[db_constraints_columns] WHERE [key_guid] = 'DC04E72A-337A-5BE1-9105-D93530190AF3') INSERT INTO [etg].[db_constraints_columns] ([key_guid], [ref_package_guid], [ref_constraint_guid], [ref_column_guid], [ref_referenced_column_guid], [pub_ordinal]) VALUES ('DC04E72A-337A-5BE1-9105-D93530190AF3', 'BF377AF7-BF95-5EE7-863D-84FA4669959B', '26E725B3-0C6B-582A-BBBC-591D01650248', '7F8C96FF-A6E0-52DB-85B6-B904466F93C6', 'E1DA7637-D537-5946-AC1F-AC15B852BD78', 1);
IF NOT EXISTS (SELECT 1 FROM [etg].[db_constraints] WHERE [key_guid] = '7B869745-7851-5EA5-9E28-15F3EABB1C4D') INSERT INTO [etg].[db_constraints] ([key_guid], [ref_package_guid], [ref_table_guid], [ref_kind_enum_guid], [ref_referenced_table_guid], [pub_name], [pub_expression], [pub_is_clustered], [pub_delete_disposition]) VALUES ('7B869745-7851-5EA5-9E28-15F3EABB1C4D', 'BF377AF7-BF95-5EE7-863D-84FA4669959B', '48E28817-340F-5882-B224-E65FD7D0E237', '7BEB7DFF-B25E-5437-B9D3-94FE6243812F', NULL, N'UQ_ama_organization_entry_name', NULL, 0, NULL);
IF NOT EXISTS (SELECT 1 FROM [etg].[db_constraints_columns] WHERE [key_guid] = 'A66B6C9B-A762-580D-98D4-242A12331520') INSERT INTO [etg].[db_constraints_columns] ([key_guid], [ref_package_guid], [ref_constraint_guid], [ref_column_guid], [ref_referenced_column_guid], [pub_ordinal]) VALUES ('A66B6C9B-A762-580D-98D4-242A12331520', 'BF377AF7-BF95-5EE7-863D-84FA4669959B', '7B869745-7851-5EA5-9E28-15F3EABB1C4D', 'E4C5B4F5-C8AC-5992-AA58-6E3105B4FE9B', NULL, 1);
IF NOT EXISTS (SELECT 1 FROM [etg].[db_constraints_columns] WHERE [key_guid] = '62963EDE-A27C-5B8C-B68D-705141806206') INSERT INTO [etg].[db_constraints_columns] ([key_guid], [ref_package_guid], [ref_constraint_guid], [ref_column_guid], [ref_referenced_column_guid], [pub_ordinal]) VALUES ('62963EDE-A27C-5B8C-B68D-705141806206', 'BF377AF7-BF95-5EE7-863D-84FA4669959B', '7B869745-7851-5EA5-9E28-15F3EABB1C4D', '42FC180E-EB0C-51BC-9F95-C3BF86A4ACEA', NULL, 2);
IF NOT EXISTS (SELECT 1 FROM [etg].[db_constraints_columns] WHERE [key_guid] = '126BDDC8-5C74-55FA-B856-8A085BBE5DC8') INSERT INTO [etg].[db_constraints_columns] ([key_guid], [ref_package_guid], [ref_constraint_guid], [ref_column_guid], [ref_referenced_column_guid], [pub_ordinal]) VALUES ('126BDDC8-5C74-55FA-B856-8A085BBE5DC8', 'BF377AF7-BF95-5EE7-863D-84FA4669959B', '7B869745-7851-5EA5-9E28-15F3EABB1C4D', '37B1540F-D012-5DA7-BB78-2B7C6E40A713', NULL, 3);
IF NOT EXISTS (SELECT 1 FROM [etg].[db_indexes] WHERE [key_guid] = '49D4BC94-C320-56CE-891F-9A753764DB51') INSERT INTO [etg].[db_indexes] ([key_guid], [ref_package_guid], [ref_table_guid], [pub_name], [pub_is_unique], [pub_is_clustered]) VALUES ('49D4BC94-C320-56CE-891F-9A753764DB51', 'BF377AF7-BF95-5EE7-863D-84FA4669959B', '48E28817-340F-5882-B224-E65FD7D0E237', N'IX_ama_organization_name', 0, 0);
IF NOT EXISTS (SELECT 1 FROM [etg].[db_indexes_columns] WHERE [key_guid] = 'C44263F2-C6D2-5070-937C-638A682F3F71') INSERT INTO [etg].[db_indexes_columns] ([key_guid], [ref_package_guid], [ref_index_guid], [ref_column_guid], [pub_ordinal], [pub_is_descending], [pub_is_included]) VALUES ('C44263F2-C6D2-5070-937C-638A682F3F71', 'BF377AF7-BF95-5EE7-863D-84FA4669959B', '49D4BC94-C320-56CE-891F-9A753764DB51', 'E4C5B4F5-C8AC-5992-AA58-6E3105B4FE9B', 1, 0, 0);
IF NOT EXISTS (SELECT 1 FROM [etg].[db_indexes_columns] WHERE [key_guid] = '0B32FF61-45C9-53EC-A636-425773E0B456') INSERT INTO [etg].[db_indexes_columns] ([key_guid], [ref_package_guid], [ref_index_guid], [ref_column_guid], [pub_ordinal], [pub_is_descending], [pub_is_included]) VALUES ('0B32FF61-45C9-53EC-A636-425773E0B456', 'BF377AF7-BF95-5EE7-863D-84FA4669959B', '49D4BC94-C320-56CE-891F-9A753764DB51', '37B1540F-D012-5DA7-BB78-2B7C6E40A713', 2, 0, 0);
GO

-- =====================================================================
-- Batch 6: entries and threads: the organization stands with the other ref_ columns; an entry can be verbatim
-- =====================================================================
UPDATE [etg].[db_columns] SET [pub_ordinal] = -8, [priv_modified_on] = SYSDATETIMEOFFSET() WHERE [key_guid] = 'B694C422-D151-596B-B7EF-5C1612E9FF75';
UPDATE [etg].[db_columns] SET [pub_ordinal] = -9, [priv_modified_on] = SYSDATETIMEOFFSET() WHERE [key_guid] = '6693D894-04C5-5547-8BC5-84FA553EE037';
UPDATE [etg].[db_columns] SET [pub_ordinal] = -10, [priv_modified_on] = SYSDATETIMEOFFSET() WHERE [key_guid] = '6C2B58BF-2377-5FD8-974B-2FB29A30BD98';
UPDATE [etg].[db_columns] SET [pub_ordinal] = -11, [priv_modified_on] = SYSDATETIMEOFFSET() WHERE [key_guid] = 'C208E6A0-EB0B-5F1B-BBB1-480002DB976B';
UPDATE [etg].[db_columns] SET [pub_ordinal] = -12, [priv_modified_on] = SYSDATETIMEOFFSET() WHERE [key_guid] = '0BAB177F-1818-5A83-A1B8-FEB9AD4B9DEE';
UPDATE [etg].[db_columns] SET [pub_ordinal] = -13, [priv_modified_on] = SYSDATETIMEOFFSET() WHERE [key_guid] = '61BC788D-68E4-5AA8-8C81-F3376AFD6CAA';
UPDATE [etg].[db_columns] SET [pub_ordinal] = -14, [priv_modified_on] = SYSDATETIMEOFFSET() WHERE [key_guid] = '608BB305-E09F-5A89-86D0-BFC1D938C9B2';
UPDATE [etg].[db_columns] SET [pub_ordinal] = -15, [priv_modified_on] = SYSDATETIMEOFFSET() WHERE [key_guid] = '03799094-A331-5AFE-8522-644EFBC6BBE2';
UPDATE [etg].[db_columns] SET [pub_ordinal] = -16, [priv_modified_on] = SYSDATETIMEOFFSET() WHERE [key_guid] = 'FC6B9FA1-56A4-5DB4-B0BC-91EFB5C9CEDA';
UPDATE [etg].[db_columns] SET [pub_ordinal] = -18, [priv_modified_on] = SYSDATETIMEOFFSET() WHERE [key_guid] = '5869BD27-6CCA-56FA-BBB1-CC026971F1CE';
UPDATE [etg].[db_columns] SET [pub_ordinal] = -19, [priv_modified_on] = SYSDATETIMEOFFSET() WHERE [key_guid] = '24A0D267-920B-5682-8D33-628EA32CDEA6';
UPDATE [etg].[db_columns] SET [pub_ordinal] = -20, [priv_modified_on] = SYSDATETIMEOFFSET() WHERE [key_guid] = '3939EF59-DFE7-55A5-B506-744A84D07E4C';
UPDATE [etg].[db_columns] SET [pub_ordinal] = -21, [priv_modified_on] = SYSDATETIMEOFFSET() WHERE [key_guid] = '2EC61947-B264-588E-B054-205B57605134';
UPDATE [etg].[db_columns] SET [pub_ordinal] = -22, [priv_modified_on] = SYSDATETIMEOFFSET() WHERE [key_guid] = '1F07E54E-73A3-5771-AE7D-82907CDF3388';
UPDATE [etg].[db_columns] SET [pub_ordinal] = -4, [priv_modified_on] = SYSDATETIMEOFFSET() WHERE [key_guid] = 'ED8FE5FB-2216-56FA-87E4-E908176B5658';
UPDATE [etg].[db_columns] SET [pub_ordinal] = -5, [priv_modified_on] = SYSDATETIMEOFFSET() WHERE [key_guid] = '4065958D-B227-536B-A734-15D017C569CF';
UPDATE [etg].[db_columns] SET [pub_ordinal] = -6, [priv_modified_on] = SYSDATETIMEOFFSET() WHERE [key_guid] = '4CA7998D-6749-56BE-B34F-BE6699F9C717';
UPDATE [etg].[db_columns] SET [pub_ordinal] = -7, [priv_modified_on] = SYSDATETIMEOFFSET() WHERE [key_guid] = 'D710E77F-7D67-50AE-8CC0-19133ADC0044';
UPDATE [etg].[db_columns] SET [pub_ordinal] = -8, [priv_modified_on] = SYSDATETIMEOFFSET() WHERE [key_guid] = '7AAEC330-300C-57DD-84CE-4F2E2D098D87';
UPDATE [etg].[db_columns] SET [pub_ordinal] = -9, [priv_modified_on] = SYSDATETIMEOFFSET() WHERE [key_guid] = '855ACCA0-FBB8-58E1-A053-D8E2E34DEFFF';
UPDATE [etg].[db_columns] SET [pub_ordinal] = -10, [priv_modified_on] = SYSDATETIMEOFFSET() WHERE [key_guid] = '99AACEF8-1BE3-5354-96D1-C61C7EFCE2DC';
IF NOT EXISTS (SELECT 1 FROM [etg].[db_columns] WHERE [key_guid] = '6312391D-4774-5DE9-9224-90E04BFD556A') INSERT INTO [etg].[db_columns] ([key_guid], [ref_package_guid], [ref_table_guid], [ref_type_guid], [pub_name], [pub_ordinal], [pub_is_nullable], [pub_default_value], [pub_max_length], [pub_exclude_element]) VALUES ('6312391D-4774-5DE9-9224-90E04BFD556A', 'BF377AF7-BF95-5EE7-863D-84FA4669959B', 'C4CD48C7-3DD5-5EEB-BEFA-7831567B60B2', '0F7B6061-E19F-54EC-8DB3-8913510B0331', N'pub_is_verbatim', 17, 0, N'0', NULL, 0);
UPDATE [etg].[db_columns] SET [pub_ordinal] = 8, [priv_modified_on] = SYSDATETIMEOFFSET() WHERE [key_guid] = 'B694C422-D151-596B-B7EF-5C1612E9FF75';
UPDATE [etg].[db_columns] SET [pub_ordinal] = 9, [priv_modified_on] = SYSDATETIMEOFFSET() WHERE [key_guid] = '6693D894-04C5-5547-8BC5-84FA553EE037';
UPDATE [etg].[db_columns] SET [pub_ordinal] = 10, [priv_modified_on] = SYSDATETIMEOFFSET() WHERE [key_guid] = '6C2B58BF-2377-5FD8-974B-2FB29A30BD98';
UPDATE [etg].[db_columns] SET [pub_ordinal] = 11, [priv_modified_on] = SYSDATETIMEOFFSET() WHERE [key_guid] = 'C208E6A0-EB0B-5F1B-BBB1-480002DB976B';
UPDATE [etg].[db_columns] SET [pub_ordinal] = 12, [priv_modified_on] = SYSDATETIMEOFFSET() WHERE [key_guid] = '0BAB177F-1818-5A83-A1B8-FEB9AD4B9DEE';
UPDATE [etg].[db_columns] SET [pub_ordinal] = 13, [priv_modified_on] = SYSDATETIMEOFFSET() WHERE [key_guid] = '61BC788D-68E4-5AA8-8C81-F3376AFD6CAA';
UPDATE [etg].[db_columns] SET [pub_ordinal] = 14, [priv_modified_on] = SYSDATETIMEOFFSET() WHERE [key_guid] = '608BB305-E09F-5A89-86D0-BFC1D938C9B2';
UPDATE [etg].[db_columns] SET [pub_ordinal] = 15, [priv_modified_on] = SYSDATETIMEOFFSET() WHERE [key_guid] = '03799094-A331-5AFE-8522-644EFBC6BBE2';
UPDATE [etg].[db_columns] SET [pub_ordinal] = 16, [priv_modified_on] = SYSDATETIMEOFFSET() WHERE [key_guid] = 'FC6B9FA1-56A4-5DB4-B0BC-91EFB5C9CEDA';
UPDATE [etg].[db_columns] SET [pub_ordinal] = 18, [priv_modified_on] = SYSDATETIMEOFFSET() WHERE [key_guid] = '5869BD27-6CCA-56FA-BBB1-CC026971F1CE';
UPDATE [etg].[db_columns] SET [pub_ordinal] = 19, [priv_modified_on] = SYSDATETIMEOFFSET() WHERE [key_guid] = '24A0D267-920B-5682-8D33-628EA32CDEA6';
UPDATE [etg].[db_columns] SET [pub_ordinal] = 20, [priv_modified_on] = SYSDATETIMEOFFSET() WHERE [key_guid] = '3939EF59-DFE7-55A5-B506-744A84D07E4C';
UPDATE [etg].[db_columns] SET [pub_ordinal] = 21, [priv_modified_on] = SYSDATETIMEOFFSET() WHERE [key_guid] = '2EC61947-B264-588E-B054-205B57605134';
UPDATE [etg].[db_columns] SET [pub_ordinal] = 22, [priv_modified_on] = SYSDATETIMEOFFSET() WHERE [key_guid] = '1F07E54E-73A3-5771-AE7D-82907CDF3388';
UPDATE [etg].[db_columns] SET [pub_ordinal] = 4, [priv_modified_on] = SYSDATETIMEOFFSET() WHERE [key_guid] = 'ED8FE5FB-2216-56FA-87E4-E908176B5658';
UPDATE [etg].[db_columns] SET [pub_ordinal] = 5, [priv_modified_on] = SYSDATETIMEOFFSET() WHERE [key_guid] = '4065958D-B227-536B-A734-15D017C569CF';
UPDATE [etg].[db_columns] SET [pub_ordinal] = 6, [priv_modified_on] = SYSDATETIMEOFFSET() WHERE [key_guid] = '4CA7998D-6749-56BE-B34F-BE6699F9C717';
UPDATE [etg].[db_columns] SET [pub_ordinal] = 7, [priv_modified_on] = SYSDATETIMEOFFSET() WHERE [key_guid] = 'D710E77F-7D67-50AE-8CC0-19133ADC0044';
UPDATE [etg].[db_columns] SET [pub_ordinal] = 8, [priv_modified_on] = SYSDATETIMEOFFSET() WHERE [key_guid] = '7AAEC330-300C-57DD-84CE-4F2E2D098D87';
UPDATE [etg].[db_columns] SET [pub_ordinal] = 9, [priv_modified_on] = SYSDATETIMEOFFSET() WHERE [key_guid] = '855ACCA0-FBB8-58E1-A053-D8E2E34DEFFF';
UPDATE [etg].[db_columns] SET [pub_ordinal] = 10, [priv_modified_on] = SYSDATETIMEOFFSET() WHERE [key_guid] = '99AACEF8-1BE3-5354-96D1-C61C7EFCE2DC';
GO

-- =====================================================================
-- Batch 7: guards and the version
-- =====================================================================
DECLARE @failed NVARCHAR(400) = NULL;
IF @failed IS NULL AND NOT ((SELECT COUNT(*) FROM [etg].[primitives_enums_types] WHERE [key_guid] IN ('DB51DB38-B1F8-53B3-8D57-FBD1C0A46D97', 'A357F434-B652-5219-866E-15314E6DDD71')) = 2) SET @failed = N'guard 1: the 2 primitives_enums_types rows exist';
IF @failed IS NULL AND NOT ((SELECT COUNT(*) FROM [etg].[primitives_enums] WHERE [key_guid] IN ('B93CC397-1590-59C5-83C6-D00B5620E64C', 'A75BBA87-8103-5610-AE10-D1CF99C2E8F6', '51767FB9-A815-57FF-A625-F777CEDF8830', '9DC9B989-A83B-54E2-A6D7-74F0045A6195', '2F9F692C-2AA8-55A8-8541-A42E9998D45A', '2BAC15F9-2AC0-55DC-91BD-48398FA80937')) = 6) SET @failed = N'guard 2: the 6 primitives_enums rows exist';
IF @failed IS NULL AND NOT ((SELECT COUNT(*) FROM [etg].[db_columns] WHERE [key_guid] IN ('01DEED70-18A8-5A47-98DD-2AA41C8C5ED8', 'E07EF690-C64F-5510-9AF7-4A4C5735D6C4', 'E4C5B4F5-C8AC-5992-AA58-6E3105B4FE9B', '7F8C96FF-A6E0-52DB-85B6-B904466F93C6', '6312391D-4774-5DE9-9224-90E04BFD556A')) = 5) SET @failed = N'guard 3: the 5 db_columns rows exist';
IF @failed IS NULL AND NOT ((SELECT COUNT(*) FROM [etg].[db_constraints] WHERE [key_guid] IN ('873D2252-859B-5167-961D-E07C63AE0856', 'C2CE088C-A0FC-5671-930A-3821230468AB', '167BEB5A-9210-54EB-A6F6-8F599461FF6C', 'E7D4581C-B801-5A35-99C9-70109CCDEA4F', '26E725B3-0C6B-582A-BBBC-591D01650248', '7B869745-7851-5EA5-9E28-15F3EABB1C4D')) = 6) SET @failed = N'guard 4: the 6 db_constraints rows exist';
IF @failed IS NULL AND NOT ((SELECT COUNT(*) FROM [etg].[db_constraints_columns] WHERE [key_guid] IN ('5D16FD77-8767-5DE5-AAD1-C063AA126462', 'FE758961-731E-5E70-91CB-738DE3B4D8AF', 'F66F9049-A167-534B-B76D-598281E79976', '59D1E72B-E09E-58FC-BA07-5CB553D20DFE', 'C316C3AF-5DE5-5033-A5A8-D913172C5A0B', 'DC04E72A-337A-5BE1-9105-D93530190AF3', 'A66B6C9B-A762-580D-98D4-242A12331520', '62963EDE-A27C-5B8C-B68D-705141806206', '126BDDC8-5C74-55FA-B856-8A085BBE5DC8')) = 9) SET @failed = N'guard 5: the 9 db_constraints_columns rows exist';
IF @failed IS NULL AND NOT ((SELECT COUNT(*) FROM [etg].[db_indexes] WHERE [key_guid] IN ('49D4BC94-C320-56CE-891F-9A753764DB51')) = 1) SET @failed = N'guard 6: the 1 db_indexes rows exist';
IF @failed IS NULL AND NOT ((SELECT COUNT(*) FROM [etg].[db_indexes_columns] WHERE [key_guid] IN ('C44263F2-C6D2-5070-937C-638A682F3F71', '0B32FF61-45C9-53EC-A636-425773E0B456')) = 2) SET @failed = N'guard 7: the 2 db_indexes_columns rows exist';
IF @failed IS NULL AND NOT (OBJECT_ID(N'dbo.agent_memory_contradictions', N'U') IS NULL AND NOT EXISTS (SELECT 1 FROM [etg].[db_tables] WHERE [key_guid] = '73E6E072-B028-5330-A6F5-CC2ED4E6D094')) SET @failed = N'guard 8: agent_memory_contradictions is gone, table and rows';
IF @failed IS NULL AND NOT ((SELECT COUNT(DISTINCT [pub_ordinal]) FROM [etg].[db_columns] WHERE [ref_table_guid] = 'D01570B8-05C5-5C35-ADB1-9EA864319C4A' AND [pub_ordinal] BETWEEN 1 AND 15) = 15 AND (SELECT COUNT(*) FROM [etg].[db_columns] WHERE [ref_table_guid] = 'D01570B8-05C5-5C35-ADB1-9EA864319C4A') = 15) SET @failed = N'guard 9: agent_memory_documents declares 15 columns, numbered 1 to 15';
IF @failed IS NULL AND NOT ((SELECT COUNT(DISTINCT [pub_ordinal]) FROM [etg].[db_columns] WHERE [ref_table_guid] = '48E28817-340F-5882-B224-E65FD7D0E237' AND [pub_ordinal] BETWEEN 1 AND 10) = 10 AND (SELECT COUNT(*) FROM [etg].[db_columns] WHERE [ref_table_guid] = '48E28817-340F-5882-B224-E65FD7D0E237') = 10) SET @failed = N'guard 10: agent_memory_aliases declares 10 columns, numbered 1 to 10';
IF @failed IS NULL AND NOT ((SELECT COUNT(DISTINCT [pub_ordinal]) FROM [etg].[db_columns] WHERE [ref_table_guid] = 'C4CD48C7-3DD5-5EEB-BEFA-7831567B60B2' AND [pub_ordinal] BETWEEN 1 AND 22) = 22) SET @failed = N'guard 11: the columns of dbo.agent_memory_entries are numbered 1 to 22';
IF @failed IS NULL AND NOT ((SELECT COUNT(DISTINCT [pub_ordinal]) FROM [etg].[db_columns] WHERE [ref_table_guid] = '3B153295-F584-51CC-96DB-A760E079399C' AND [pub_ordinal] BETWEEN 1 AND 12) = 12) SET @failed = N'guard 12: the columns of dbo.agent_memory_threads are numbered 1 to 12';
IF @failed IS NULL AND NOT (NOT EXISTS (SELECT 1 FROM [etg].[primitives_enums_types] WHERE [pub_name] IN (N'memory_contradiction_state', N'memory_contradiction_resolution', N'memory_document_fidelity'))) SET @failed = N'guard 13: the three enum types are gone';
IF @failed IS NULL AND NOT (NOT EXISTS (SELECT 1 FROM [dbo].[agent_memory_documents] WHERE [ref_organization_guid] IS NULL OR [ref_format_enum_guid] IS NULL)) SET @failed = N'guard 14: every document has its organization and its format';
IF @failed IS NULL AND NOT (NOT EXISTS (SELECT 1 FROM [dbo].[agent_memory_aliases])) SET @failed = N'guard 15: agent_memory_aliases is empty';
IF @failed IS NULL
BEGIN
  UPDATE [dbo].[service_packages_manifest] SET [pub_version] = '0.3.9', [priv_modified_on] = SYSDATETIMEOFFSET() WHERE [key_guid] = 'BF377AF7-BF95-5EE7-863D-84FA4669959B';
END
ELSE
BEGIN
  DECLARE @msg NVARCHAR(500) = N'v0.3.9: memory keeps its version; ' + @failed;
  THROW 50000, @msg, 1;
END
GO
