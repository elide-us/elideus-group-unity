"""Offline Setup checks. Only the IdP and the database boundary are mocked."""
import re
import uuid
from unittest import IsolatedAsyncioTestCase
from unittest.mock import AsyncMock, Mock, patch

from fastapi import FastAPI
from httpx import ASGITransport, AsyncClient

from server.core.auth_execution_providers import IdentityClaims
from server.kernel import DATABASE_VERSION
from server.lifespan import lifespan
from server.setup.setup_module import SetupModule


class SetupTests(IsolatedAsyncioTestCase):
  async def asyncSetUp(self):
    app = FastAPI()
    self.setup = s = SetupModule(app)
    self.actor = str(uuid.uuid4()).upper()
    s._namespace = uuid.UUID("decafbad-cafe-fade-babe-c0ffee420dab")
    s._folder = "migrations/v" + DATABASE_VERSION
    s._installer = "installer.sql"
    s._files = {n: {"version": DATABASE_VERSION} for n in ("kernel", "core", "setup")}
    s._queries = {name: name for name in (
      "db:contracts:db:physical_table_count:1", "db:system:accounts:administrator_claim:1",
      "db:service:system:initialization_read:1",
      "db:system:accounts:entitlement_grant:1", "db:service:packages:manifest_seal:1")}
    self.service = s._key("system_accounts_users", "service")
    self.admin = s._key("service_security_roles", "ROLE_SERVICE_ADMIN")
    self.group = s._key("service_security_roles", "ROLE_GLOBAL_ADMIN")
    self.config = [{"pub_key": "database_version", "pub_value": "0.3.7"},
                   {"pub_key": "oauth_sign_in_seconds", "pub_value": "600"}]
    self.manifest = [{"key_guid": s._key("service_packages_manifest", name), "pub_name": name,
                      "pub_version": DATABASE_VERSION, "pub_is_sealed": True} for name in s._files]
    self.active = [{"ref_role_guid": self.group}]
    self.user = {"key_guid": self.actor, "ref_kind_enum_guid": s._key("primitives_enums", "account_kind.INTERACTIVE"),
                 "pub_is_enabled": True}
    self.answers = {
      "physical_table_count": {"pub_table_count": 62},
      "configuration_read_all": self.config,
      "identity_read_by_subject": {"ref_user_guid": self.actor},
      "role_read_all": [{"pub_name": "ROLE_GLOBAL_ADMIN", "key_guid": self.group},
                        {"pub_name": "ROLE_SERVICE_ADMIN", "key_guid": self.admin}],
      "role_group_read_all": [{"ref_group_guid": self.group, "ref_member_guid": self.admin}],
      "role_read_active": self.active,
      "manifest_read_all": self.manifest,
      "entitlement_read_all": [{"key_guid": str(uuid.uuid4()), "pub_name": n} for n in ("FIRST", "SECOND", "THIRD")],
    }

    async def query(op, params):
      name = op.split(":")[3]
      if name == "user_read":
        if params == (self.service,):
          return {"key_guid": self.service, "pub_is_enabled": True,
                  "ref_kind_enum_guid": s._key("primitives_enums", "account_kind.SERVICE")}
        return self.user
      if name == "configuration_read_version":
        return self.config[0]
      if name == "administrator_claim":
        self.claims.append(params)
        self.user["key_guid"] = params[1]
        self.config.pop()
        return {"key_guid": params[1]}
      return self.answers[name]

    self.claims = []
    s._connect = AsyncMock()
    s._provider = AsyncMock()
    s._provider.execute.return_value = 1
    s._worker = AsyncMock()
    s._management = AsyncMock()
    s._query = AsyncMock(side_effect=query)
    s._identity = Mock()
    s._identity.sign_in_address.return_value = "https://idp.invalid/"
    s._identity.exchange = AsyncMock(return_value="synthetic")
    s._identity.fetch_keys = AsyncMock(return_value=[])
    s._identity.verify = AsyncMock()
    s._identity.disconnect = AsyncMock()
    await s.open()
    self.addAsyncCleanup(s.close)
    self.client = self.browser()

  def browser(self):
    c = AsyncClient(transport=ASGITransport(app=self.setup.app), base_url="https://test.invalid")
    self.addAsyncCleanup(c.aclose)
    return c

  def pending(self):
    self.config[0]["pub_value"] = DATABASE_VERSION
    flag = {"pub_key": "TEMP_INIT_FLAG", "pub_value": "1", "pub_can_initialize": True,
            "key_guid": self.setup._key("service_system_configuration", "TEMP_INIT_FLAG"), "ref_package_guid": None}
    self.config.append(flag)
    self.answers["initialization_read"] = [{**self.config[0],
      "key_guid": self.setup._key("service_system_configuration", "database_version"),
      "ref_package_guid": self.setup._key("service_packages_manifest", "kernel")}, flag]
    self.answers["identity_read_by_subject"] = {"ref_user_guid": None}
    return flag

  async def form(self, client=None):
    response = await (client or self.client).get("/")
    self.assertEqual(response.status_code, 200)
    self.assertIn("no-store", response.headers["cache-control"])
    return dict(re.findall(r'name="(step|proof)" value="([^"]+)"', response.text))

  async def challenge(self, client=None):
    c = client or self.client
    response = await c.post("/", data=await self.form(c))
    self.assertEqual(response.status_code, 303)
    state, nonce = self.setup._identity.sign_in_address.call_args.args
    self.setup._identity.verify.return_value = IdentityClaims(provider="MICROSOFT", subject=str(uuid.uuid4()), display="synthetic", nonce=nonce)
    return "/oauth/callback/microsoft?code=synthetic&state=" + state

  async def login(self):
    response = await self.client.get(await self.challenge())
    self.assertEqual(response.status_code, 303)

  async def test_startup_and_direct_post_do_not_upgrade(self):
    s = self.setup
    self.assertIsNone(s._task)
    response = await self.client.get("/")
    self.assertIn("Sign in with Microsoft", response.text)
    self.assertNotIn("Prepare the database", response.text)
    self.assertNotIn("0.3.7", response.text)
    for fragment in ("HttpOnly", "Secure", "SameSite=lax", "Path=/"):
      self.assertIn(fragment, response.headers["set-cookie"])
    self.assertEqual((await self.client.post("/?step=0")).status_code, 403)
    self.assertEqual((await self.client.post("/", data={"step": "1", "proof": "wrong"})).status_code, 403)
    s._worker.run.assert_not_called()
    s._provider.execute.assert_not_called()

  async def test_replay_and_cross_browser(self):
    other = self.browser()
    login = await self.form()
    self.assertEqual((await other.post("/", data=login)).status_code, 403)
    callback = await self.challenge()
    self.assertEqual((await other.get(callback)).status_code, 403)
    self.assertEqual((await self.client.get(callback + "&state=duplicate")).status_code, 403)
    self.assertEqual((await self.client.get(callback)).status_code, 303)
    self.assertEqual((await self.client.get(callback)).status_code, 403)
    step = await self.form()
    self.assertEqual(step["step"], "0")
    self.assertEqual((await self.form(other))["step"], "-1")
    self.assertEqual((await other.post("/", data=step)).status_code, 403)
    self.assertEqual((await self.client.post("/", data={**step, "step":"1"})).status_code, 403)
    self.assertIsNone(self.setup._task)

  async def test_expired_and_wrong_nonce(self):
    callback = await self.challenge()
    self.setup._identity.verify.return_value.nonce = "wrong"
    self.assertEqual((await self.client.get(callback)).status_code, 403)
    callback = await self.challenge()
    for browser in self.setup._browsers.values():
      browser.expires = 0
    self.assertEqual((await self.client.get(callback)).status_code, 403)
    self.assertEqual((await self.form())["step"], "-1")

  async def test_disabled_unknown_non_admin_and_automation(self):
    self.user["pub_is_enabled"] = False
    self.assertEqual((await self.client.get(await self.challenge())).status_code, 403)
    self.user["pub_is_enabled"] = True
    self.active.clear()
    self.assertEqual((await self.client.get(await self.challenge())).status_code, 403)
    self.active.append({"ref_role_guid": self.admin})
    for actor in (None, self.service, str(uuid.uuid4())):
      self.answers["identity_read_by_subject"] = {"ref_user_guid": actor}
      self.assertEqual((await self.client.get(await self.challenge())).status_code, 403)
    self.assertFalse(self.claims)

  async def test_direct_admin_revoked_before_post(self):
    self.active[:] = [{"ref_role_guid": self.admin}]
    self.answers["role_group_read_all"] = []
    await self.login()
    form = await self.form()
    self.active.clear()
    self.assertEqual((await self.client.post("/", data=form)).status_code, 403)
    self.assertIsNone(self.setup._task)
    self.assertEqual((await self.form())["step"], "-1")

  async def test_inherited_admin_upgrade_and_repeat(self):
    await self.login()
    s = self.setup
    contexts = []
    async def worker(context, script):
      contexts.append(context)
      self.config[0]["pub_value"] = DATABASE_VERSION
      return 1
    s._worker.run.side_effect = worker
    form = await self.form()
    with self.assertLogs("setup_module", level="INFO") as logs:
      self.assertEqual((await self.client.post("/", data=form)).status_code, 303)
      await s._task
    self.assertEqual(len(contexts), 3)
    self.assertEqual(contexts[0].ref_actor_guid, self.actor)
    self.assertEqual(contexts[0].ref_principal_guid, self.service)
    self.assertEqual(contexts[0].ref_channel_enum_guid, s._key("primitives_enums", "security_channel.SETUP"))
    self.assertIn("v0.3.8_setup.sql", str(logs.output))
    self.assertIn("event=complete", str(logs.output))
    self.assertNotIn("INSERT INTO", str(logs.output))
    self.assertEqual((await self.client.post("/", data=form)).status_code, 403)
    self.assertEqual(await self.form(), {})
    self.assertEqual(len(contexts), 3)

  async def test_upgrade_failure_reports_last_script_and_requires_new_action(self):
    await self.login()
    s = self.setup
    form = await self.form()
    s._worker.run.side_effect = [3, 3, RuntimeError("opaque")]
    with self.assertLogs("setup_module") as logs:
      await self.client.post("/", data=form)
      await s._task
    self.assertIn("operation=v0.3.8_setup.sql", str(logs.output))
    self.assertIn("last_commit=v0.3.8_kernel.sql", str(logs.output))
    self.assertNotIn("opaque", str(logs.output))
    self.assertEqual((await self.client.post("/", data=form)).status_code, 403)
    self.assertEqual((await self.form())["step"], "0")
    self.assertEqual((await self.form(self.browser()))["step"], "-1")
    self.assertEqual(s._worker.run.await_count, 3)

  async def test_inconsistent_installed_manifest_never_reports_success(self):
    await self.login()
    self.config[0]["pub_value"] = DATABASE_VERSION
    with patch.dict(self.manifest[0], {"pub_version":"0.3.7"}):
      self.assertEqual((await self.client.get("/")).status_code, 503)
    self.manifest.append({"pub_name":"extra", "pub_version":DATABASE_VERSION, "pub_is_sealed":False,
                          "key_guid":self.setup._key("service_packages_manifest", "extra")})
    self.assertEqual((await self.client.get("/")).status_code, 503)
    self.setup._provider.execute.assert_not_called()

  async def test_unreadable_is_never_blank(self):
    for answer in (None, [], {}, {"pub_table_count":False}, {"pub_table_count":-1}):
      self.answers["physical_table_count"] = answer
      self.assertEqual((await self.client.get("/")).status_code, 503)
    self.setup._query.side_effect = RuntimeError("opaque")
    self.assertEqual((await self.client.get("/")).status_code, 503)
    self.setup._worker.run.assert_not_called()

  async def test_blank_installer_and_pending_restart(self):
    self.answers["physical_table_count"] = {"pub_table_count":0}
    async def install(_):
      self.answers["physical_table_count"] = {"pub_table_count":62}
      self.pending()
      self.manifest[-1]["pub_is_sealed"] = False
    self.setup._apply = AsyncMock(side_effect=install)
    await self.setup.open()
    await self.setup._task
    self.setup._apply.assert_awaited_once_with("installer.sql")
    self.assertEqual((await self.form())["step"], "1")
    self.manifest[-1]["pub_is_sealed"] = True
    await self.setup.open()
    self.assertEqual((await self.form(self.browser()))["step"], "2")
    self.setup._apply.assert_awaited_once()

  async def test_invalid_pending_and_missing_flag(self):
    self.config[0]["pub_value"] = DATABASE_VERSION
    self.active.clear()
    self.assertEqual((await self.form())["step"], "-1")
    flag = self.pending()
    for field, value in (("pub_value","0"), ("ref_package_guid",self.service), ("key_guid",self.actor), ("pub_can_initialize",False)):
      with patch.dict(flag, {field:value}):
        self.assertEqual((await self.client.get("/")).status_code, 503)
    with patch.dict(self.answers["initialization_read"][0], {"ref_package_guid": self.actor}):
      self.assertEqual((await self.client.get("/")).status_code, 503)
    self.manifest.pop()
    self.assertEqual((await self.client.get("/")).status_code, 503)
    self.assertFalse(self.claims)

  async def test_unconfirmed_claim_never_starts_remaining_grants(self):
    self.pending()
    callback = await self.challenge()
    read = self.setup._query.side_effect
    async def interrupted(op, params):
      if op.endswith(":administrator_claim:1"):
        raise RuntimeError("opaque")
      return await read(op, params)
    self.setup._query.side_effect = interrupted
    with self.assertLogs("setup_module") as logs:
      self.assertEqual((await self.client.get(callback)).status_code, 503)
    self.assertIn("outcome=unknown", str(logs.output))
    self.assertIn("inspect=marker_account_and_grants", str(logs.output))
    self.assertNotIn("opaque", str(logs.output))
    self.setup._provider.execute.assert_not_called()
    self.assertEqual((await self.client.get(callback)).status_code, 403)

  async def test_second_browser_cannot_finish_an_obsolete_claim(self):
    self.pending()
    other = self.browser()
    callback = await self.challenge(other)
    other_claims = self.setup._identity.verify.return_value
    await self.login()
    self.setup._identity.verify.return_value = other_claims
    self.assertEqual((await other.get(callback)).status_code, 403)
    self.assertEqual((await self.form(other))["step"], "-1")
    self.assertEqual(len(self.claims), 1)

  async def test_partial_grant_never_reopens_claim(self):
    self.pending()
    self.setup._provider.execute.side_effect = [-1,1]
    with self.assertLogs("setup_module", level="INFO") as logs:
      await self.login()
    self.assertIn("last_commit=administrator_and_first_grant", str(logs.output))
    self.assertIn("outcome=partial", str(logs.output))
    self.assertEqual(self.setup._provider.execute.await_count, 2)
    self.assertEqual(len(self.claims), 1)
    self.assertEqual(self.claims[0][9], self.group)
    self.assertIn("failed", (await self.client.get("/")).text)
    self.assertEqual((await self.form(self.browser()))["step"], "-1")
    self.answers["identity_read_by_subject"] = {"ref_user_guid": self.user["key_guid"]}
    self.client = self.browser()
    await self.login()
    self.assertEqual(await self.form(), {})
    self.assertEqual(len(self.claims), 1)

  async def test_failure_after_committed_merge(self):
    self.pending()
    self.manifest[-1]["pub_is_sealed"] = False
    s = self.setup
    s._provider.execute.side_effect = [1,-1]
    async def install():
      await s._merge("dbo","first",{"key_guid":self.actor})
      await s._merge("dbo","second",{"key_guid":self.actor})
    s._install_packages = install
    with self.assertLogs("setup_module", level="INFO") as logs:
      await self.client.post("/", data=await self.form())
      await s._task
    self.assertIn("merge.dbo.first.1", str(logs.output))
    self.assertIn("outcome=partial_or_unknown", str(logs.output))
    self.assertNotIn("rolled_back", str(logs.output))

  async def test_restart_continues_only_the_unsealed_package(self):
    self.pending()
    s = self.setup
    for name, package in s._files.items():
      package.update(package=name, rows=[])
    s._files["setup"]["rows"] = [{"schema":"etg", "table":"components", "data":{"key_guid":self.actor}}]
    self.manifest[-1]["pub_is_sealed"] = False
    self.answers["dependency_read_all"] = []
    self.answers["physical_table_list"] = [{"ss_name":"etg","st_name":"components"}]
    self.answers["physical_table_list_with_package_column"] = self.answers["physical_table_list"]
    s._materialize = AsyncMock()
    s._provider.execute.side_effect = [1, 1, -1, 1, 1, 1]
    for attempt in range(2):
      client = self.browser()
      form = await self.form(client)
      self.assertEqual(form["step"], "1")
      self.assertEqual((await client.post("/", data=form)).status_code, 303)
      await s._task
      self.assertEqual(s._provider.execute.await_count, 3 * (attempt + 1))
      self.assertEqual(s._provider.execute.call_args.args[1], (self.manifest[-1]["key_guid"],))
      if not attempt:
        self.assertIn("failed", (await client.get("/")).text)
        await s.open()
    self.manifest[-1]["pub_is_sealed"] = True
    self.assertEqual((await self.form(client))["step"], "2")
    self.assertFalse(self.claims)

  async def test_flag_off(self):
    with patch.dict("os.environ", {"SETUP_ENABLED":"0"}), patch("server.lifespan.LifecycleManager") as lifecycle, patch("server.lifespan.SetupModule") as setup:
      lifecycle.return_value = AsyncMock()
      async with lifespan(FastAPI()):
        lifecycle.return_value.startup.assert_awaited_once()
        setup.assert_not_called()
