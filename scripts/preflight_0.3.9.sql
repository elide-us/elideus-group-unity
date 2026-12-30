-- Read only. Run before the 0.3.9 scripts and again after Setup has finished.
-- Result 1: declared tables whose columns the database holds differently
--           (missing on one side, another position, another nullability).
--           Before 0.3.9 every row is a table the rebuild will act on beyond
--           what the sheet lists. After Setup it must be empty.
-- Result 2: rows with no package, by table. After 0.3.9 it must be empty.
WITH [d] AS (
  SELECT [dt].[pub_schema] AS [s], [dt].[pub_name] AS [t], [dc].[pub_name] AS [c], [dc].[pub_ordinal] AS [o], [dc].[pub_is_nullable] AS [n]
  FROM [etg].[db_columns] AS [dc] JOIN [etg].[db_tables] AS [dt] ON [dt].[key_guid] = [dc].[ref_table_guid]
), [p] AS (
  SELECT [ss].[name] AS [s], [st].[name] AS [t], [sc].[name] AS [c], [sc].[is_nullable] AS [n],
         ROW_NUMBER() OVER (PARTITION BY [st].[object_id] ORDER BY [sc].[column_id]) AS [o]
  FROM [sys].[columns] AS [sc] JOIN [sys].[tables] AS [st] ON [st].[object_id] = [sc].[object_id] JOIN [sys].[schemas] AS [ss] ON [ss].[schema_id] = [st].[schema_id]
)
SELECT COALESCE([d].[s], [p].[s]) AS [schema], COALESCE([d].[t], [p].[t]) AS [table], COALESCE([d].[c], [p].[c]) AS [column],
       [d].[o] AS [declared_ordinal], [p].[o] AS [physical_position], [d].[n] AS [declared_nullable], [p].[n] AS [physical_nullable]
FROM [d] FULL JOIN [p] ON [p].[s] = [d].[s] AND [p].[t] = [d].[t] AND [p].[c] = [d].[c]
WHERE EXISTS (SELECT 1 FROM [etg].[db_tables] AS [x] WHERE [x].[pub_schema] = COALESCE([d].[s], [p].[s]) AND [x].[pub_name] = COALESCE([d].[t], [p].[t]))
  AND OBJECT_ID(QUOTENAME(COALESCE([d].[s], [p].[s])) + N'.' + QUOTENAME(COALESCE([d].[t], [p].[t])), N'U') IS NOT NULL
  AND ([d].[c] IS NULL OR [p].[c] IS NULL OR [d].[o] <> [p].[o] OR [d].[n] <> [p].[n])
ORDER BY 1, 2, 4;

DECLARE @s NVARCHAR(MAX) = N'';
SELECT @s = @s + N'SELECT ''' + [ss].[name] + N'.' + [st].[name] + N''' AS [table], COUNT(*) AS [rows_with_no_package] FROM ' + QUOTENAME([ss].[name]) + N'.' + QUOTENAME([st].[name]) + N' WHERE [ref_package_guid] IS NULL HAVING COUNT(*) > 0 UNION ALL '
FROM [sys].[columns] AS [sc] JOIN [sys].[tables] AS [st] ON [st].[object_id] = [sc].[object_id] JOIN [sys].[schemas] AS [ss] ON [ss].[schema_id] = [st].[schema_id]
WHERE [sc].[name] = N'ref_package_guid' AND [sc].[is_nullable] = 1;
IF @s = N'' SELECT N'no ref_package_guid column is nullable' AS [result];
ELSE BEGIN SET @s = LEFT(@s, LEN(@s) - 10); EXEC [sys].[sp_executesql] @s; END;

-- Result 3: what the 0.3.9 memory script refuses. Both must be 0 before it is applied.
SELECT (SELECT COUNT(*) FROM [dbo].[agent_memory_aliases]) AS [alias_rows],
       (SELECT COUNT(*) FROM [dbo].[agent_memory_documents] AS [amd] WHERE NOT EXISTS (SELECT 1 FROM [dbo].[agent_memory_entries_documents] AS [amed] WHERE [amed].[ref_document_guid] = [amd].[key_guid])) AS [documents_backing_no_entry];

-- Result 4: what a table holds that no row declares. A rebuilt table loses it:
--           constraints and indexes by name, permissions granted on the table
--           itself, triggers. Before 0.3.9 the rows expected here are none.
SELECT N'constraint' AS [kind], [ss].[name] + N'.' + [st].[name] AS [table], [o].[name] AS [name]
FROM [sys].[objects] AS [o] JOIN [sys].[tables] AS [st] ON [st].[object_id] = [o].[parent_object_id] JOIN [sys].[schemas] AS [ss] ON [ss].[schema_id] = [st].[schema_id]
WHERE [o].[type] IN ('PK', 'UQ', 'F', 'C')
  AND EXISTS (SELECT 1 FROM [etg].[db_tables] AS [dt] WHERE [dt].[pub_schema] = [ss].[name] AND [dt].[pub_name] = [st].[name])
  AND NOT EXISTS (SELECT 1 FROM [etg].[db_constraints] AS [dco] JOIN [etg].[db_tables] AS [dt] ON [dt].[key_guid] = [dco].[ref_table_guid] WHERE [dt].[pub_schema] = [ss].[name] AND [dt].[pub_name] = [st].[name] AND [dco].[pub_name] = [o].[name])
UNION ALL
SELECT N'index', [ss].[name] + N'.' + [st].[name], [si].[name]
FROM [sys].[indexes] AS [si] JOIN [sys].[tables] AS [st] ON [st].[object_id] = [si].[object_id] JOIN [sys].[schemas] AS [ss] ON [ss].[schema_id] = [st].[schema_id]
WHERE [si].[name] IS NOT NULL AND [si].[is_primary_key] = 0 AND [si].[is_unique_constraint] = 0
  AND EXISTS (SELECT 1 FROM [etg].[db_tables] AS [dt] WHERE [dt].[pub_schema] = [ss].[name] AND [dt].[pub_name] = [st].[name])
  AND NOT EXISTS (SELECT 1 FROM [etg].[db_indexes] AS [di] JOIN [etg].[db_tables] AS [dt] ON [dt].[key_guid] = [di].[ref_table_guid] WHERE [dt].[pub_schema] = [ss].[name] AND [dt].[pub_name] = [st].[name] AND [di].[pub_name] = [si].[name])
UNION ALL
SELECT N'permission ' + [dp].[state_desc] + N' ' + [dp].[permission_name], OBJECT_SCHEMA_NAME([dp].[major_id]) + N'.' + OBJECT_NAME([dp].[major_id]), USER_NAME([dp].[grantee_principal_id])
FROM [sys].[database_permissions] AS [dp] WHERE [dp].[class] = 1 AND [dp].[major_id] IN (SELECT [object_id] FROM [sys].[tables])
UNION ALL
SELECT N'trigger', OBJECT_SCHEMA_NAME([tr].[parent_id]) + N'.' + OBJECT_NAME([tr].[parent_id]), [tr].[name]
FROM [sys].[triggers] AS [tr] WHERE [tr].[parent_class] = 1
ORDER BY 1, 2, 3;
