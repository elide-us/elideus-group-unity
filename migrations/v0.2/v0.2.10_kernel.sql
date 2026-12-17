-- v0.2.10_kernel.sql: 0.2.9 -> 0.2.10. Notes: TheOracleMCP entry D1D34637-98F3-41DC-B437-F658AA78E5BA.
SET ANSI_NULLS ON;
GO
SET QUOTED_IDENTIFIER ON;
GO

-- =====================================================================
-- Batch 1: the request size limit, and what check_package tells its client
-- =====================================================================
INSERT INTO [dbo].[service_system_configuration] ([key_guid], [ref_package_guid], [pub_key], [pub_value]) VALUES ('2E4E4FE2-1D5C-5531-BD83-AE26D9B1CFDE', 'F1954052-001D-5818-90DC-1953ADA7ABA1', N'gateway_body_max_bytes', N'1048576');
UPDATE [etg].[urn_functions_channels] SET [pub_description] = N'Check a package against the type graph before it is installed, with the same reflection populate uses. Nothing is run and nothing is written. package is its name; files are its Python files, each {path, source}, path server/<package>/<file>.py; rows are its declared rows in install order, each {table, data}: table is <schema>.<name>, data the columns with key_guid and without ref_package_guid. The files are laid over the deployed source and the rows over the graph, so send only what is new or changed. Answers findings (rule, place, text), unchecked (references this check cannot follow), the components your files and rows touch, each whole, as they would be, and the responsibility of every other component beside them: if one already covers the work, the code belongs there. is_compliant is true only with no finding and nothing unchecked. Overlap is yours to judge; it is not a finding. With no files and no rows it answers what stands against the package today. A package name that is no folder name, or too much at once, is refused with the reason.', [priv_modified_on] = SYSDATETIMEOFFSET() WHERE [key_guid] = '094ACFCB-23CF-5D96-A85D-76B647FE75C5';
GO

-- =====================================================================
-- Version: the database is now at kernel 0.2.10; the three package manifest rows roll with it
-- =====================================================================
DECLARE @failed NVARCHAR(400) = NULL;
IF @failed IS NULL AND NOT (EXISTS (SELECT 1 FROM [dbo].[service_system_configuration] WHERE [key_guid] = '2E4E4FE2-1D5C-5531-BD83-AE26D9B1CFDE' AND [ref_package_guid] = 'F1954052-001D-5818-90DC-1953ADA7ABA1' AND [pub_key] = N'gateway_body_max_bytes' AND [pub_value] = N'1048576')) SET @failed = N'guard 1: the request size limit exists';
IF @failed IS NULL AND NOT (EXISTS (SELECT 1 FROM [etg].[urn_functions_channels] WHERE [key_guid] = '094ACFCB-23CF-5D96-A85D-76B647FE75C5' AND [pub_description] = N'Check a package against the type graph before it is installed, with the same reflection populate uses. Nothing is run and nothing is written. package is its name; files are its Python files, each {path, source}, path server/<package>/<file>.py; rows are its declared rows in install order, each {table, data}: table is <schema>.<name>, data the columns with key_guid and without ref_package_guid. The files are laid over the deployed source and the rows over the graph, so send only what is new or changed. Answers findings (rule, place, text), unchecked (references this check cannot follow), the components your files and rows touch, each whole, as they would be, and the responsibility of every other component beside them: if one already covers the work, the code belongs there. is_compliant is true only with no finding and nothing unchecked. Overlap is yours to judge; it is not a finding. With no files and no rows it answers what stands against the package today. A package name that is no folder name, or too much at once, is refused with the reason.')) SET @failed = N'guard 2: check_package says what it answers';
IF @failed IS NULL AND NOT ((SELECT [pub_value] FROM [dbo].[service_system_configuration] WHERE [key_guid] = '518CD840-0D12-5601-84EF-87FA6FA0E67F') IN ('0.2.9', '0.2.10')) SET @failed = N'guard 3: the database version is 0.2.9 (or already 0.2.10)';
IF @failed IS NULL
BEGIN
  UPDATE [dbo].[service_system_configuration] SET [pub_value] = '0.2.10', [priv_modified_on] = SYSDATETIMEOFFSET() WHERE [key_guid] = '518CD840-0D12-5601-84EF-87FA6FA0E67F';
  UPDATE [dbo].[service_packages_manifest] SET [pub_version] = '0.2.10', [priv_modified_on] = SYSDATETIMEOFFSET() WHERE [key_guid] = '7E203E54-5538-5C0F-B6E5-D276DCD04C36';
  UPDATE [dbo].[service_packages_manifest] SET [pub_version] = '0.2.10', [priv_modified_on] = SYSDATETIMEOFFSET() WHERE [key_guid] = 'F1954052-001D-5818-90DC-1953ADA7ABA1';
  UPDATE [dbo].[service_packages_manifest] SET [pub_version] = '0.2.10', [priv_modified_on] = SYSDATETIMEOFFSET() WHERE [key_guid] = '3051B31E-E885-52A0-A68A-2643EF82A8EC';
END
ELSE
BEGIN
  DECLARE @msg NVARCHAR(500) = N'v0.2.10: the version tail did not run; ' + @failed;
  THROW 50000, @msg, 1;
END
GO
