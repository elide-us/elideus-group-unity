-- TEMPORARY. Read-only, run on the v2.5 TEST database before it is retired.
-- Shows what ComponentBuilder / tree-walker data is there. Delete after the backup.

-- Row counts, every table
SELECT s.name AS [schema], t.name AS [table], SUM(p.rows) AS row_count
FROM sys.tables t
JOIN sys.schemas s ON s.schema_id = t.schema_id
JOIN sys.partitions p ON p.object_id = t.object_id AND p.index_id IN (0, 1)
GROUP BY s.name, t.name
ORDER BY s.name, t.name;
GO

-- Hand-authored rows: runtime keys are deterministic like the seeds, so only the dates tell them apart.
-- A day that is not a migration deploy day is builder work.
SELECT 'component_tree' AS tbl, CAST(priv_created_on AS date) AS created, CAST(priv_modified_on AS date) AS modified, COUNT(*) AS n
FROM dbo.system_objects_component_tree GROUP BY CAST(priv_created_on AS date), CAST(priv_modified_on AS date)
UNION ALL SELECT 'components', CAST(priv_created_on AS date), CAST(priv_modified_on AS date), COUNT(*)
FROM dbo.system_objects_components GROUP BY CAST(priv_created_on AS date), CAST(priv_modified_on AS date)
UNION ALL SELECT 'pages', CAST(priv_created_on AS date), CAST(priv_modified_on AS date), COUNT(*)
FROM dbo.system_objects_pages GROUP BY CAST(priv_created_on AS date), CAST(priv_modified_on AS date)
UNION ALL SELECT 'page_data_bindings', CAST(priv_created_on AS date), CAST(priv_modified_on AS date), COUNT(*)
FROM dbo.system_objects_page_data_bindings GROUP BY CAST(priv_created_on AS date), CAST(priv_modified_on AS date)
UNION ALL SELECT 'routes', CAST(priv_created_on AS date), CAST(priv_modified_on AS date), COUNT(*)
FROM dbo.system_objects_routes GROUP BY CAST(priv_created_on AS date), CAST(priv_modified_on AS date)
UNION ALL SELECT 'properties', CAST(priv_created_on AS date), CAST(priv_modified_on AS date), COUNT(*)
FROM dbo.system_objects_properties GROUP BY CAST(priv_created_on AS date), CAST(priv_modified_on AS date)
UNION ALL SELECT 'component_properties', CAST(priv_created_on AS date), CAST(priv_modified_on AS date), COUNT(*)
FROM dbo.system_objects_component_properties GROUP BY CAST(priv_created_on AS date), CAST(priv_modified_on AS date)
UNION ALL SELECT 'tree_node_properties', CAST(priv_created_on AS date), CAST(priv_modified_on AS date), COUNT(*)
FROM dbo.system_objects_tree_node_properties GROUP BY CAST(priv_created_on AS date), CAST(priv_modified_on AS date)
ORDER BY 1, 2, 3;
GO

-- Every layout as an indented tree: the copy to read without restoring the database.
-- A root shared by several routes repeats once per route.
WITH tree AS (
  SELECT n.key_guid, n.key_guid AS root_guid, 0 AS depth,
         CAST(RIGHT('00000' + CAST(n.pub_sequence AS varchar(10)), 5) + ':' + CAST(n.key_guid AS char(36)) AS varchar(4000)) AS sort_path
  FROM dbo.system_objects_component_tree n
  WHERE n.ref_parent_guid IS NULL
  UNION ALL
  SELECT c.key_guid, t.root_guid, t.depth + 1,
         CAST(t.sort_path + '/' + RIGHT('00000' + CAST(c.pub_sequence AS varchar(10)), 5) + ':' + CAST(c.key_guid AS char(36)) AS varchar(4000))
  FROM dbo.system_objects_component_tree c
  JOIN tree t ON c.ref_parent_guid = t.key_guid
)
SELECT r.pub_path, p.pub_slug,
       REPLICATE('  ', t.depth) + c.pub_name AS node,
       c.pub_category, n.pub_label, n.pub_field_binding, n.pub_sequence,
       n.pub_rpc_operation, n.pub_rpc_contract, n.pub_mutation_operation, n.key_guid
FROM tree t
JOIN dbo.system_objects_component_tree n ON n.key_guid = t.key_guid
JOIN dbo.system_objects_components c ON c.key_guid = n.ref_component_guid
LEFT JOIN dbo.system_objects_pages p ON p.ref_root_component_guid = t.root_guid
LEFT JOIN dbo.system_objects_routes r ON r.ref_root_node_guid = t.root_guid
ORDER BY t.root_guid, t.sort_path
OPTION (MAXRECURSION 100);
GO

-- Property values in force: component defaults, then the node overrides on top of them.
SELECT 'component' AS scope, c.pub_name AS owner, p.pub_name AS property, cp.pub_value
FROM dbo.system_objects_component_properties cp
JOIN dbo.system_objects_components c ON c.key_guid = cp.ref_component_guid
JOIN dbo.system_objects_properties p ON p.key_guid = cp.ref_property_guid
UNION ALL
SELECT 'node', COALESCE(n.pub_label, c.pub_name), p.pub_name, np.pub_value
FROM dbo.system_objects_tree_node_properties np
JOIN dbo.system_objects_component_tree n ON n.key_guid = np.ref_tree_node_guid
JOIN dbo.system_objects_components c ON c.key_guid = n.ref_component_guid
JOIN dbo.system_objects_properties p ON p.key_guid = np.ref_property_guid
ORDER BY 1, 2, 3;
GO
