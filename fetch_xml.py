import os
import json
import time
from dataclasses import dataclass
from typing import Dict, Any, Optional

import requests
import yaml
import xml.etree.ElementTree as ET
from xml.dom import minidom


@dataclass
class IterateConfig:
    name: str
    start: int
    end: int
    step: int = 1


def load_config(path: str) -> Dict[str, Any]:
    with open(path, "r", encoding="utf-8") as fp:
        return yaml.safe_load(fp)


def ensure_dir(path: str) -> None:
    os.makedirs(path, exist_ok=True)


def pretty_xml(xml_text: str) -> str:
    # 원본이 invalid한 경우를 대비해 try
    try:
        parsed = minidom.parseString(xml_text.encode("utf-8"))
        return parsed.toprettyxml(indent="  ")
    except Exception:
        return xml_text  # 실패하면 원본 그대로


def extract_summary(xml_text: str) -> Dict[str, Any]:
    """
    XML 구조가 제각각이라, '루트 태그/직계 child 태그들/총 element 수' 같은
    아주 안전한 요약만 만든다. 필요하면 여기서 도메인에 맞게 커스터마이즈.
    """
    root = ET.fromstring(xml_text)
    all_elems = list(root.iter())
    return {
        "root_tag": root.tag,
        "direct_children": [c.tag for c in list(root)[:50]],
        "element_count": len(all_elems),
    }


def build_headers(cfg: Dict[str, Any]) -> Dict[str, str]:
    headers = dict(cfg.get("api", {}).get("headers", {}) or {})
    bearer = (cfg.get("auth", {}) or {}).get("bearer_token")
    if bearer:
        headers["Authorization"] = f"Bearer {bearer}"
    return headers


def build_params(cfg: Dict[str, Any], iterate_value: int) -> Dict[str, Any]:
    params = dict((cfg.get("params", {}) or {}).get("fixed", {}) or {})
    it = (cfg.get("params", {}) or {}).get("iterate", {}) or {}
    iterate_name = it.get("name")
    if iterate_name:
        params[iterate_name] = iterate_value

    # api key를 query param으로 넣는 케이스 지원
    api_key_qp = (cfg.get("auth", {}) or {}).get("api_key_query_param")
    if api_key_qp and api_key_qp.get("name") and api_key_qp.get("value") is not None:
        params[api_key_qp["name"]] = api_key_qp["value"]

    return params


def request_once(cfg: Dict[str, Any], iterate_value: int) -> str:
    base_url = cfg["api"]["base_url"]
    method = (cfg["api"].get("method") or "GET").upper()
    timeout = cfg["api"].get("timeout_sec", 30)
    headers = build_headers(cfg)
    params = build_params(cfg, iterate_value)

    if method == "GET":
        r = requests.get(base_url, params=params, headers=headers, timeout=timeout)
    elif method == "POST":
        # POST인데 form-data로 받는 경우를 기본으로
        r = requests.post(base_url, data=params, headers=headers, timeout=timeout)
    else:
        raise ValueError(f"Unsupported method: {method}")

    r.raise_for_status()

    # 서버가 text/xml이 아닌 걸로 보내도 일단 text로 받음
    return r.text

def iter_values(iter_cfg: dict):
    if "values" in iter_cfg:
        for v in iter_cfg["values"]:
            yield v
    else:
        start = iter_cfg["start"]
        end = iter_cfg["end"]
        step = iter_cfg.get("step", 1)

        # 숫자 or 문자열 숫자 모두 허용
        s = int(start)
        e = int(end)
        st = int(step)

        width = max(len(str(start)), len(str(end)))
        for i in range(s, e + 1, st):
            yield str(i).zfill(width)

def main(config_path: str = "config.yml") -> None:
    cfg = load_config(config_path)

    out_dir = cfg.get("output", {}).get("dir", "./out")
    ensure_dir(out_dir)

    it_raw = cfg.get("params", {}).get("iterate", {})
    iterate = IterateConfig(
        name=it_raw["name"],
        start=int(it_raw["start"]),
        end=int(it_raw["end"]),
        step=int(it_raw.get("step", 1)),
    )

    sleep_sec = float(cfg.get("runtime", {}).get("sleep_sec", 0))
    
    iter_cfg = cfg["params"]["iterate"]

    for v in iter_values(iter_cfg):
        try:
            xml_text = request_once(cfg, v)

            xml_path = os.path.join(
                out_dir,
                cfg["output"]["filename_template"].format(
                    iterate_name=iterate.name,
                    iterate_value=v,
                )
            )

            with open(xml_path, "w", encoding="utf-8") as fp:
                fp.write(pretty_xml(xml_text))

            print(f"[OK] {iterate.name}={v} -> {xml_path}")

        except Exception as e:
            print(f"[ERROR] {iterate.name}={v} -> {e}")

        if sleep_sec > 0:
            time.sleep(sleep_sec)

if __name__ == "__main__":
    main()