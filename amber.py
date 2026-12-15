
import os
import re
import time
import requests
import xml.etree.ElementTree as ET

from datetime import datetime, timedelta, timezone
from threading import Lock
from flask import Blueprint, jsonify

amber = Blueprint("amber", __name__)

API_URL = "https://www.safe182.go.kr/api/lcm/amberList.do"

KST = timezone(timedelta(hours=9))
CACHE_TTL = 600

cache = {}
cache_lock = Lock()


def parse_response(response):
    try:
        return response.json()
    except ValueError:
        pass

    try:
        root = ET.fromstring(response.content)

        if root.tag.lower() not in ("html", "xhtml"):
            result = root.findtext(".//result")
            total = root.findtext(".//totalCount")

            if result is not None:
                items = []

                for item in root.findall(".//list"):
                    if item.find("nm") is not None:
                        items.append({
                            child.tag: child.text
                            for child in item
                        })

                if not items:
                    for item in root.findall(".//item"):
                        items.append({
                            child.tag: child.text
                            for child in item
                        })

                return {
                    "result": result,
                    "totalCount": total or len(items),
                    "list": items
                }

    except ET.ParseError:
        pass

    title_match = re.search(
        r"<title[^>]*>(.*?)</title>",
        response.text,
        re.IGNORECASE | re.DOTALL
    )

    title = (
        title_match.group(1).strip()
        if title_match else "확인 불가"
    )

    raise RuntimeError(
        "HTML 응답 수신 / "
        f"페이지 제목: {title[:100]} / "
        f"HTTP: {response.status_code} / "
        f"리다이렉트 횟수: {len(response.history)} / "
        f"응답 크기: {len(response.content)}"
    )


def fetch_amber():
    date = datetime.now(KST).strftime("%Y%m%d")

    with cache_lock:
        now = time.monotonic()

        if (
            cache.get("date") == date
            and now - cache.get("time", 0) < CACHE_TTL
        ):
            return cache["data"]

        user_id = os.getenv("SAFE182_ID", "").strip()
        auth_key = os.getenv("SAFE182_AUTH_KEY", "").strip()

        if not user_id or not auth_key:
            raise RuntimeError("경찰청 인증 정보 누락")

        payload = {
            "esntlId": user_id,
            "authKey": auth_key,
            "occrde": date,
            "rowSize": 20,
            "page": 1
        }

        headers = {
            "Accept": "application/json, application/xml",
            "Content-Type": "application/x-www-form-urlencoded"
        }

        response = requests.post(
            API_URL,
            data=payload,
            headers=headers,
            timeout=20
        )

        response.raise_for_status()

        raw = parse_response(response)

        if not isinstance(raw, dict):
            raise RuntimeError("API 응답 구조 오류")

        code = raw.get("result", raw.get("resultCode"))

        if str(code) != "00":
            raise RuntimeError(
                f"경찰청 오류 코드: {code}"
            )

        items = []

        for item in raw.get("list") or []:
            if not isinstance(item, dict):
                continue

            items.append({
                "nm": item.get("nm"),
                "age": item.get("age"),
                "ageNow": item.get("ageNow"),
                "sexdstnDscd": item.get("sexdstnDscd"),
                "occrde": item.get("occrde"),
                "occrAdres": item.get("occrAdres"),
                "alldressingDscd": item.get(
                    "alldressingDscd"
                )
            })

        try:
            total = int(raw.get("totalCount", len(items)))
        except (ValueError, TypeError):
            total = len(items)

        data = {
            "success": True,
            "source": "경찰청",
            "date": datetime.now(KST).strftime("%Y-%m-%d"),
            "totalCount": total,
            "list": items
        }

        cache.update({
            "date": date,
            "time": time.monotonic(),
            "data": data
        })

        return data


def error_response(error):
    data = {
        "success": False,
        "message": "실종경보 API 연결 실패"
    }

    if isinstance(error, RuntimeError):
        data["error"] = str(error)

    elif isinstance(error, requests.exceptions.Timeout):
        data["error"] = "응답 시간 초과"

    elif isinstance(error, requests.exceptions.HTTPError):
        data["error"] = "HTTP 오류"

        if error.response is not None:
            data["httpStatus"] = error.response.status_code

    else:
        data["errorType"] = type(error).__name__

    return jsonify(data), 502


@amber.route("/api/amber/status", methods=["GET"])
def amber_status():
    try:
        data = fetch_amber()

        return jsonify({
            "success": True,
            "message": "경찰청 실종경보 API 연결 성공",
            "source": "경찰청",
            "date": data["date"],
            "totalCount": data["totalCount"]
        })

    except Exception as error:
        return error_response(error)


@amber.route("/api/amber/latest", methods=["GET"])
def amber_latest():
    try:
        return jsonify(fetch_amber())

    except Exception as error:
        return error_response(error)
