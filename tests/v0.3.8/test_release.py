"""Read release contracts and capture generator output without a database."""
import glob
import json
import os
import sys
import uuid
from pathlib import Path
from unittest import IsolatedAsyncioTestCase
from unittest.mock import AsyncMock, Mock, mock_open, patch

from fastapi import FastAPI

from server.setup.setup_module import MIGRATIONS, SetupModule

NAMESPACE = "DECAFBAD-CAFE-FADE-BABE-C0FFEE420DAB"
with patch("dotenv.load_dotenv"), patch.dict(os.environ, {"NS_HASH": NAMESPACE}):
  from scripts import scriptlib


class ReleaseTests(IsolatedAsyncioTestCase):
  async def test_prior_release_reads_before_upgrade(self):
    setup = SetupModule(FastAPI())
    files = glob.glob
    release = Path(MIGRATIONS) / "v0.3.7"
    def previous(pattern):
      if pattern.endswith("kernel.json.gz"):
        return [str(release / "kernel.json.gz")]
      return files(pattern)
    connection = AsyncMock()
    providers = {"mssql_transaction_provider": Mock(return_value=connection),
                 "mssql_management_provider": Mock(), "mssql_management_worker": Mock()}
    with (patch.dict(os.environ, {"NS_HASH": NAMESPACE, "SQL_PROVIDER": "AZURE_SQL_CONNECTION_STRING",
                                  "AZURE_SQL_CONNECTION_STRING": "synthetic"}),
          patch("server.setup.setup_module.discover_classes", return_value=providers),
          patch("server.setup.setup_module.glob.glob", side_effect=previous)):
      await setup._connect()
    setup._begin(None)
    for op in ("contracts:db:physical_table_list", "service:system:configuration_read_all",
               "system:accounts:identity_read_by_subject", "system:accounts:user_read",
               "system:accounts:role_read_active", "service:security:role_read_all", "service:security:role_group_read_all"):
      self.assertTrue(setup._queries["db:" + op + ":1"].startswith("SELECT "))
    connection.query.side_effect = [[{"ss_name":"dbo", "st_name":"service_system_configuration"}],
                                    [{"pub_key":"database_version", "pub_value":"0.3.7"}], []]
    self.assertEqual(await setup._inspect(), ("initialized", "0.3.7"))
    with self.assertRaises(ValueError):
      await setup._inspect()
    connection.execute.assert_not_called()

  async def test_blank_seed_is_one_insert(self):
    items = [{"key_guid": guid, "pub_is_sealed": 1} for guid in
             (scriptlib.KERNEL_GUID, scriptlib.CORE_GUID, scriptlib.SETUP_GUID)]
    schema = {name: [] for name in ("tables", "columns", "constraints", "indexes", "procedures")}
    with (patch.object(scriptlib, "_read_seed_table_list", return_value=[{"pub_name":scriptlib.MANIFEST_TABLE}]),
          patch.object(scriptlib, "_read_table_projection", return_value=("dbo", list(items[0]), items)),
          patch.object(scriptlib, "_read_schema", return_value=schema),
          patch("builtins.open", mock_open()) as output):
      await scriptlib.make_installer(None)
    text = output().write.call_args.args[0]
    self.assertLess(text.index("VIEW DEFINITION"), text.index("INSERT INTO"))
    self.assertIn("EXISTS (SELECT 1 FROM sys.tables)", text)
    self.assertEqual(text.count("INSERT INTO [dbo].[service_system_configuration]"), 1)
    self.assertIn("'database_version', '0.3.8'),", text)
    self.assertIn("'3071178F-F0A5-5C64-9458-C1C0738F4DD5', NULL, 'TEMP_INIT_FLAG', '1')", text)
    self.assertTrue(all(not r["pub_is_sealed"] for r in items))

  async def test_export_does_not_read_runtime_tables(self):
    for name in ("system_accounts_clients", "system_accounts_identities", "system_discord_guilds",
                 "system_organizations", "system_workflow_queue", "agent_memory_entries", "new_runtime_table"):
      with patch.object(scriptlib, "_query_json", return_value=[{"key_guid":"id","pub_schema":"dbo"}]) as read:
        if name == "system_discord_guilds":
          self.assertEqual((await scriptlib._read_table_projection(None, name, "owner"))[2], [])
        else:
          with self.assertRaises(ValueError):
            await scriptlib._read_table_projection(None, name, "owner")
        read.assert_awaited_once()

  async def test_missing_owner_and_unclassified_seed_stop_before_read(self):
    for name, owner in (("service_system_configuration", None), ("service_security_roles", "owner")):
      with (patch.object(scriptlib, "_query_json", return_value=[{"key_guid":"id","pub_schema":"dbo"}]) as read,
            patch.object(scriptlib, "_read_seed_column_projection", return_value=["key_guid"])):
        with self.assertRaises(ValueError):
          await scriptlib._read_table_projection(None, name, owner)
        read.assert_awaited_once()

  async def test_only_developer_defaults_are_selected(self):
    with (patch.object(scriptlib, "_query_json", side_effect=[[{"key_guid":"id","pub_schema":"dbo"}], []]) as read,
          patch.object(scriptlib, "_read_seed_column_projection", return_value=["key_guid","ref_package_guid","pub_key"])):
      await scriptlib._read_table_projection(None, "service_system_configuration", "owner")
    _, statement, params = read.call_args.args
    self.assertIn("ref_package_guid IN (?) AND pub_key IN (", statement)
    self.assertIn("key_guid <> ?", statement)
    self.assertEqual(params[0], "owner")
    self.assertEqual(params[-1], scriptlib._guid("service_system_configuration", "TEMP_INIT_FLAG"))
    self.assertIn("oauth_sign_in_seconds", params)
    for name in ("TEMP_INIT_FLAG", "discord_bot_name", "discord_system_channel_id"):
      self.assertNotIn(name, params)

  async def test_repl_refuses_marker_by_key_or_guid(self):
    marker = scriptlib._guid("service_system_configuration", "TEMP_INIT_FLAG")
    for name, key in (("temp_init_flag ", scriptlib.KERNEL_GUID), ("other", marker.lower())):
      row = {"table":"service_system_configuration", "schema":"dbo", "data":{"key_guid":key,"pub_key":name}}
      package = {"package":"kernel", "version":"0.3.8", "rows":[row]}
      with patch("builtins.open", mock_open(read_data=json.dumps(package))), self.assertRaises(ValueError):
        await scriptlib.install(None, "fixture.json")

  async def test_repl_uses_the_shared_claim_inside_its_transaction(self):
    identity = Mock()
    identity.InteractiveBrowserCredential.return_value.authenticate.return_value = Mock(
      username="synthetic@example.invalid", tenant_id="fixture", home_account_id=str(uuid.uuid4()) + ".fixture")
    grants = [{"pub_name":name, "key_guid":str(uuid.uuid4())} for name in ("FIRST", "SECOND")]
    for confirmed in (True, False):
      async def response(conn, statement, params=()):
        if statement == "shared claim":
          self.assertEqual(len(params), 13)
          self.assertEqual(params[9], scriptlib._guid("service_security_roles", "ROLE_GLOBAL_ADMIN"))
          self.assertEqual(params[11], grants[0]["key_guid"])
          return {"key_guid":params[1]} if confirmed else {}
        if "administrator_claim:1" in statement:
          return [{"pub_query_mssql":"shared claim"}]
        if "service_security_entitlements" in statement:
          return grants
        return []
      with (patch.dict(sys.modules, {"azure.identity":identity}), patch.dict(os.environ, {"ENTRA_CLIENT_ID":"fixture"}),
            patch.object(scriptlib, "_query_json", side_effect=response),
            patch.object(scriptlib, "_execute") as execute, patch("builtins.print") as output):
        if confirmed:
          await scriptlib.init_admin(None)
          self.assertEqual(execute.await_count, 3)
          self.assertEqual(execute.await_args_list[1].args[2][2], grants[1]["key_guid"])
          self.assertEqual(execute.call_args.args[1], "COMMIT TRANSACTION")
        else:
          with self.assertRaises(RuntimeError):
            await scriptlib.init_admin(None)
          self.assertEqual(execute.await_count, 2)
          self.assertIn("ROLLBACK TRANSACTION", execute.call_args.args[1])
        self.assertEqual(execute.await_args_list[0].args[1], "BEGIN TRANSACTION")
        self.assertNotIn("synthetic@example.invalid", str(output.call_args_list))
