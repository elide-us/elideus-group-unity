-- TEMPORARY. Read-only, run on the v2.5 TEST database before it is retired.
-- One result set, every ComponentBuilder row as JSON: the reference copy, and what gets diffed against
-- the v2.5 migrations to find rows no migration seeds. Save the grid as a file. Delete after the backup.
-- The last three tables are written by the query builder at runtime.

SELECT 'components' AS tbl, (SELECT t.* FOR JSON PATH, WITHOUT_ARRAY_WRAPPER, INCLUDE_NULL_VALUES) AS row_json FROM dbo.system_objects_components t
UNION ALL SELECT 'component_tree', (SELECT t.* FOR JSON PATH, WITHOUT_ARRAY_WRAPPER, INCLUDE_NULL_VALUES) FROM dbo.system_objects_component_tree t
UNION ALL SELECT 'properties', (SELECT t.* FOR JSON PATH, WITHOUT_ARRAY_WRAPPER, INCLUDE_NULL_VALUES) FROM dbo.system_objects_properties t
UNION ALL SELECT 'component_properties', (SELECT t.* FOR JSON PATH, WITHOUT_ARRAY_WRAPPER, INCLUDE_NULL_VALUES) FROM dbo.system_objects_component_properties t
UNION ALL SELECT 'tree_node_properties', (SELECT t.* FOR JSON PATH, WITHOUT_ARRAY_WRAPPER, INCLUDE_NULL_VALUES) FROM dbo.system_objects_tree_node_properties t
UNION ALL SELECT 'pages', (SELECT t.* FOR JSON PATH, WITHOUT_ARRAY_WRAPPER, INCLUDE_NULL_VALUES) FROM dbo.system_objects_pages t
UNION ALL SELECT 'page_data_bindings', (SELECT t.* FOR JSON PATH, WITHOUT_ARRAY_WRAPPER, INCLUDE_NULL_VALUES) FROM dbo.system_objects_page_data_bindings t
UNION ALL SELECT 'routes', (SELECT t.* FOR JSON PATH, WITHOUT_ARRAY_WRAPPER, INCLUDE_NULL_VALUES) FROM dbo.system_objects_routes t
UNION ALL SELECT 'types', (SELECT t.* FOR JSON PATH, WITHOUT_ARRAY_WRAPPER, INCLUDE_NULL_VALUES) FROM dbo.system_objects_types t
UNION ALL SELECT 'type_controls', (SELECT t.* FOR JSON PATH, WITHOUT_ARRAY_WRAPPER, INCLUDE_NULL_VALUES) FROM dbo.system_objects_type_controls t
UNION ALL SELECT 'rpc_models', (SELECT t.* FOR JSON PATH, WITHOUT_ARRAY_WRAPPER, INCLUDE_NULL_VALUES) FROM dbo.system_objects_rpc_models t
UNION ALL SELECT 'rpc_model_fields', (SELECT t.* FOR JSON PATH, WITHOUT_ARRAY_WRAPPER, INCLUDE_NULL_VALUES) FROM dbo.system_objects_rpc_model_fields t
UNION ALL SELECT 'queries', (SELECT t.* FOR JSON PATH, WITHOUT_ARRAY_WRAPPER, INCLUDE_NULL_VALUES) FROM dbo.system_objects_queries t
ORDER BY 1, 2;
GO
