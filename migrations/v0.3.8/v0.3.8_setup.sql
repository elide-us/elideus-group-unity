-- v0.3.8_setup.sql: 0.3.7 -> 0.3.8. Notes: TheOracleMCP entry E0A4272E-A22A-4F2C-98DE-6452016F2920.
SET ANSI_NULLS ON;
GO
SET QUOTED_IDENTIFIER ON;
GO

-- =====================================================================
-- Batch 1: setup draws the first administrator's membership number; organizations travel in package files
-- =====================================================================
IF NOT EXISTS (SELECT 1 FROM [etg].[modules_db_operations] WHERE [key_guid] = '9FB7AB15-3A6D-5613-B0C1-411D06C9F29F') INSERT INTO [etg].[modules_db_operations] ([key_guid], [ref_package_guid], [ref_module_guid], [ref_operation_guid]) VALUES ('9FB7AB15-3A6D-5613-B0C1-411D06C9F29F', '3051B31E-E885-52A0-A68A-2643EF82A8EC', 'ED336D9C-614D-57F0-9393-C0AF403AC864', 'B1C78F65-BABD-5299-B5B2-CF5F4D9498DC');
IF NOT EXISTS (SELECT 1 FROM [dbo].[service_packages_tables] WHERE [key_guid] = '5A45732E-062B-5F4D-B48F-D9097F488062') INSERT INTO [dbo].[service_packages_tables] ([key_guid], [ref_package_guid], [ref_table_guid]) VALUES ('5A45732E-062B-5F4D-B48F-D9097F488062', '3051B31E-E885-52A0-A68A-2643EF82A8EC', '11C09E3D-4857-5B1C-AC34-FC95B4D42AC9');
GO

-- =====================================================================
-- Batch 2: guards and the version
-- =====================================================================
DECLARE @failed NVARCHAR(400) = NULL;
IF @failed IS NULL AND NOT ((SELECT COUNT(*) FROM [etg].[modules_db_operations] WHERE [key_guid] IN ('9FB7AB15-3A6D-5613-B0C1-411D06C9F29F')) = 1) SET @failed = N'guard 1: the 1 modules_db_operations rows exist';
IF @failed IS NULL AND NOT ((SELECT COUNT(*) FROM [dbo].[service_packages_tables] WHERE [key_guid] IN ('5A45732E-062B-5F4D-B48F-D9097F488062')) = 1) SET @failed = N'guard 2: the 1 service_packages_tables rows exist';
IF @failed IS NULL AND NOT ((SELECT COUNT(*) FROM [dbo].[service_packages_manifest] WHERE [key_guid] IN ('7E203E54-5538-5C0F-B6E5-D276DCD04C36', 'F1954052-001D-5818-90DC-1953ADA7ABA1', 'BF377AF7-BF95-5EE7-863D-84FA4669959B') AND [pub_version] = '0.3.8') = 3) SET @failed = N'guard 3: core, kernel and memory are at 0.3.8: apply their scripts first';
IF @failed IS NULL
BEGIN
  UPDATE [dbo].[service_packages_manifest] SET [pub_version] = '0.3.8', [priv_modified_on] = SYSDATETIMEOFFSET() WHERE [key_guid] = '3051B31E-E885-52A0-A68A-2643EF82A8EC';
  UPDATE [dbo].[service_system_configuration] SET [pub_value] = '0.3.8', [priv_modified_on] = SYSDATETIMEOFFSET() WHERE [key_guid] = '518CD840-0D12-5601-84EF-87FA6FA0E67F';
END
ELSE
BEGIN
  DECLARE @msg NVARCHAR(500) = N'v0.3.8: the version tail did not run; ' + @failed;
  THROW 50000, @msg, 1;
END
GO
