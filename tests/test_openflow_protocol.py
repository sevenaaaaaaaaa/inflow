"""OpenFlow Platform v3 ForwardAuth + AI Proxy 双向协议测试（inFlow）."""

from __future__ import annotations

import json
import pytest
from fastapi.testclient import TestClient

from insflow.agent.llm import LLMGateway
from insflow.core.openflow_sdk import sign_actor_headers
from insflow.server.app import app


def test_forward_auth_satisfies_saas_guard(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("INSFLOW_SAAS", "1")
    monkeypatch.setenv("OPENFLOW_BRIDGE_SECRET", "if_bridge_sec_01")

    with TestClient(app, follow_redirects=False) as client:
        # 匿名访问 /console → 303 重定向至登录页
        r_anon = client.get("/console")
        assert r_anon.status_code == 303
        assert "/console/login" in r_anon.headers.get("location", "")

        # 合法 ForwardAuth 签名头 → 放行（不再跳转登录页）
        hdrs = sign_actor_headers("admin", "admin:1", "admin", "if_bridge_sec_01", email="ops@example.com", tenant="acme")
        r_ok = client.get("/console", headers=hdrs)
        assert r_ok.status_code == 200

        # 篡改签名 → 拒绝并跳登录页
        bad = dict(hdrs)
        bad["X-OpenFlow-Tenant"] = "evil"
        r_bad = client.get("/console", headers=bad)
        assert r_bad.status_code == 303


def test_llm_gateway_resolves_openflow_ai_proxy(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.delenv("OPENAI_API_KEY", raising=False)
    monkeypatch.setenv("OPENFLOW_BASE_URL", "http://openflow.local")
    monkeypatch.setenv("OPENFLOW_BRIDGE_SECRET", "if_ai_tok_77")

    gw = LLMGateway(workspace_id="acme")
    assert gw.available is True
    assert gw._proxy_url == "http://openflow.local/api/ai-proxy.php"
    assert gw._proxy_headers["Authorization"] == "Bearer if_ai_tok_77"
    assert gw._proxy_headers["X-OpenFlow-Plugin-Id"] == "insight-flow"
    assert gw._proxy_headers["X-OpenFlow-Tenant"] == "acme"
