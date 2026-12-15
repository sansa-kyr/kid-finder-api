
import os
import time
import requests

from datetime import datetime, timedelta, timezone
from threading import Lock
from flask import Blueprint, jsonify

amber = Blueprint("amber", __name__)

API_URL = "https://www.safe182.go.kr/api/lcm/amberList.do"

KST = timezone(timedelta(hours=9))

CACHE_TTL = 600
cache = {}
cache_lock = Lock()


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
            "rowSize": 20,
            "page": 1,
            "occrde": date,
            "writngTrgetDscds[]": ["010"],
            "xmlUseYN": "N"
        }

        response = requests.post(
            API_URL,
            data=payload,
            timeout=20
        )

        response.raise_for_status()

        try:
            raw = response.json()
        except ValueError:
            raise RuntimeError(
                "JSON 응답 변환 실패 / Content-Type: "
                + response.headers.get(
                    "Content-Type", "unknown"
                )
            )

        if not isinstance(raw, dict):
            raise RuntimeError("잘못된 API 응답 구조")

        result_code = raw.get(
            "result",
            raw.get("resultCode")
        )

        if str(result_code) != "00":
            raise RuntimeError(
                f"경찰청 오류 코드: {result_code}"
            )

        raw_items = raw.get("list") or []

        if not isinstance(raw_items, list):
            raise RuntimeError("실종경보 목록 형식 오류")

        items = []

        for item in raw_items:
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
            total_count = int(
                raw.get("totalCount", len(items))
            )
        except (ValueError, TypeError):
            total_count = len(items)

        data = {
            "success": True,
            "source": "경찰청",
            "date": datetime.now(KST).strftime("%Y-%m-%d"),
            "totalCount": total_count,
            "list": items
        }

        cache.update({
            "date": date,
            "time": time.monotonic(),
            "data": data
        })

        return data


def error_response(error):
    result = {
        "success": False,
        "message": "실종경보 API 연결 실패"
    }

    if isinstance(error, requests.exceptions.Timeout):
        result["error"] = "API 응답 시간 초과"

    elif isinstance(error, requests.exceptions.HTTPError):
        result["error"] = "HTTP 응답 오류"

        if error.response is not None:
            result["httpStatus"] = error.response.status_code

    elif isinstance(error, requests.exceptions.ConnectionError):
        result["error"] = "경찰청 서버 연결 실패"

    elif isinstance(error, RuntimeError):
        result["error"] = str(error)

    else:
        result["errorType"] = type(error).__name__

    return jsonify(result), 502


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
