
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
        raw = response.json()

        if str(raw.get("result")) != "00":
            raise RuntimeError("경찰청 실종경보 조회 실패")

        items = []

        for item in raw.get("list", []):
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

        data = {
            "success": True,
            "source": "경찰청",
            "date": datetime.now(KST).strftime("%Y-%m-%d"),
            "totalCount": int(raw.get("totalCount", len(items))),
            "list": items
        }

        cache.update({
            "date": date,
            "time": now,
            "data": data
        })

        return data


@amber.route("/api/amber/status", methods=["GET"])
def amber_status():
    try:
        data = fetch_amber()

        return jsonify({
            "success": True,
            "message": "경찰청 실종경보 API 연결 성공",
            "source": "경찰청",
            "totalCount": data["totalCount"]
        })

    except Exception:
        return jsonify({
            "success": False,
            "message": "실종경보 API 연결 실패"
        }), 502


@amber.route("/api/amber/latest", methods=["GET"])
def amber_latest():
    try:
        return jsonify(fetch_amber())

    except Exception:
        return jsonify({
            "success": False,
            "message": "실종경보 조회 실패"
        }), 502
