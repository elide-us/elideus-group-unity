-- Drop all foreign keys
DECLARE @sql NVARCHAR(MAX) = N'';
SELECT @sql += 'ALTER TABLE [' + s.name + '].[' + t.name + '] DROP CONSTRAINT [' + fk.name + '];' + CHAR(13)
FROM sys.foreign_keys fk
JOIN sys.tables t ON fk.parent_object_id = t.object_id
JOIN sys.schemas s ON t.schema_id = s.schema_id;
EXEC sp_executesql @sql;
GO

-- Drop all tables
DECLARE @sql NVARCHAR(MAX) = N'';
SELECT @sql += 'DROP TABLE [' + s.name + '].[' + t.name + '];' + CHAR(13)
FROM sys.tables t
JOIN sys.schemas s ON t.schema_id = s.schema_id;
EXEC sp_executesql @sql;
GO

-- Drop all stored procedures
DECLARE @sql NVARCHAR(MAX) = N'';
SELECT @sql += 'DROP PROCEDURE [' + s.name + '].[' + p.name + '];' + CHAR(13)
FROM sys.procedures p
JOIN sys.schemas s ON p.schema_id = s.schema_id;
EXEC sp_executesql @sql;
GO

-- Drop all views
DECLARE @sql NVARCHAR(MAX) = N'';
SELECT @sql += 'DROP VIEW [' + s.name + '].[' + v.name + '];' + CHAR(13)
FROM sys.views v
JOIN sys.schemas s ON v.schema_id = s.schema_id;
EXEC sp_executesql @sql;
GO

-- Prod Discord Gateway Configuration Update
UPDATE dbo.service_system_configuration
SET pub_value = N'1391617075843174531', priv_modified_on = SYSDATETIMEOFFSET()
WHERE pub_key = N'discord_system_channel_id';

UPDATE dbo.service_system_configuration
SET pub_value = N'TheOracleRPC', priv_modified_on = SYSDATETIMEOFFSET()
WHERE pub_key = N'discord_bot_name';
