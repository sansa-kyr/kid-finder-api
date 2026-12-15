
import os
import time
import math
import requests
import xml.etree.ElementTree as ET

from threading import Lock
from flask import Blueprint, jsonify, request

safety = Blueprint("safety", __name__)

API_URL = "https://www.safe182.go.kr/api/lcm/safeMap.do"

CACHE_TTL = 1800
CACHE_LIMIT = 128

cache = {}
cache_lock = Lock()


def parse_response(response):
    try:
        return response.json()
    except ValueError:
        pass

    try:
        root = ET.fromstring(response.content)

        code = root.findtext(".//result")

        if code is not None:
            items = []

            for node in root.iter():
                if node.find("bsshNm") is not None:
                    items.append({
                        child.tag: child.text
                        for child in node
                    })

            return {
                "result": code,
                "totalCount": root.findtext(
                    ".//totalCount"
                ) or len(items),
                "list": items
            }

    except ET.ParseError:
        pass

    raise RuntimeError(
        "JSON/XML 응답 변환 실패 / Content-Type: "
        + response.headers.get(
            "Content-Type", "unknown"
        )
    )


def fetch_safety(bounds=None):
    key = tuple(bounds) if bounds else ("status",)

    with cache_lock:
        now = time.monotonic()

        saved = cache.get(key)

        if saved and now - saved["time"] < CACHE_TTL:
            return saved["data"]

        user_id = os.getenv(
            "SAFE182_ID", ""
        ).strip()

        auth_key = os.getenv(
            "SAFE182_AUTH_KEY", ""
        ).strip()

        if not user_id or not auth_key:
            raise RuntimeError(
                "경찰청 인증 정보 누락"
            )

        payload = {
            "esntlId": user_id,
            "authKey": auth_key,
            "pageIndex": 1,
            "pageUnit": 100 if bounds else 1,
            "clArray": "09"
        }

        if bounds:
            payload.update({
                "minY": bounds[0],
                "minX": bounds[1],
                "maxY": bounds[2],
                "maxX": bounds[3]
            })

        response = requests.post(
            API_URL,
            data=payload,
            headers={
                "Accept": "application/json, application/xml",
                "Content-Type":
                    "application/x-www-form-urlencoded"
            },
            timeout=20
        )

        response.raise_for_status()

        raw = parse_response(response)

        if not isinstance(raw, dict):
            raise RuntimeError("API 응답 구조 오류")

        code = raw.get(
            "result", raw.get("resultCode")
        )

        if str(code) != "00":
            raise RuntimeError(
                f"경찰청 오류 코드: {code}"
            )

        items = []

        for item in raw.get("list") or []:
            if not isinstance(item, dict):
                continue

            if str(item.get("cl")) != "09":
                continue

            try:
                lat = float(item.get("lcinfoLa"))
                lng = float(item.get("lcinfoLo"))

            except (ValueError, TypeError):
                continue

            if not (
                math.isfinite(lat)
                and math.isfinite(lng)
                and 32 <= lat <= 39
                and 124 <= lng <= 132
            ):
                continue

            if bounds and not (
                bounds[0] <= lat <= bounds[2]
                and bounds[1] <= lng <= bounds[3]
            ):
                continue

            items.append({
                "id": item.get("lcSn"),
                "name": item.get("bsshNm"),
                "address": item.get("adres"),
                "detailAddress": item.get("etcAdres"),
                "type": "아동안전지킴이집",
                "lat": lat,
                "lng": lng
            })

        try:
            total = int(
                raw.get("totalCount", len(items))
            )
        except (ValueError, TypeError):
            total = len(items)

        data = {
            "success": True,
            "source": "경찰청",
            "totalCount": total,
            "displayCount": len(items),
            "list": items
        }

        if len(cache) >= CACHE_LIMIT:
            oldest = min(
                cache,
                key=lambda k: cache[k]["time"]
            )
            cache.pop(oldest, None)

        cache[key] = {
            "time": time.monotonic(),
            "data": data
        }

        return data


def error_response(error):
    result = {
        "success": False,
        "message": "안전지도 API 연결 실패"
    }

    if isinstance(error, RuntimeError):
        result["error"] = str(error)

    elif isinstance(
        error, requests.exceptions.Timeout
    ):
        result["error"] = "응답 시간 초과"

    elif isinstance(
        error, requests.exceptions.HTTPError
    ):
        result["error"] = "HTTP 응답 오류"

        if error.response is not None:
            result["httpStatus"] = (
                error.response.status_code
            )

    else:
        result["errorType"] = type(error).__name__

    return jsonify(result), 502


@safety.route(
    "/api/safety/status", methods=["GET"]
)
def safety_status():
    try:
        data = fetch_safety()

        return jsonify({
            "success": True,
            "message": "경찰청 안전지도 API 연결 성공",
            "source": "경찰청",
            "totalCount": data["totalCount"]
        })

    except Exception as error:
        return error_response(error)


@safety.route(
    "/api/safety/map", methods=["GET"]
)
def safety_map():
    try:
        bounds = [
            float(request.args[name])
            for name in (
                "minY", "minX", "maxY", "maxX"
            )
        ]

        min_y, min_x, max_y, max_x = bounds

        if not all(
            math.isfinite(v) for v in bounds
        ):
            raise ValueError()

        if not (
            -90 <= min_y < max_y <= 90
            and -180 <= min_x < max_x <= 180
        ):
            raise ValueError()

        if (
            max_y - min_y > 1
            or max_x - min_x > 1
        ):
            return jsonify({
                "success": False,
                "message": "지도를 더 확대해 주세요."
            }), 400

    except (ValueError, TypeError, KeyError):
        return jsonify({
            "success": False,
            "message": "지도 좌표 범위 오류"
        }), 400

    try:
        return jsonify(fetch_safety(bounds))

    except Exception as error:
        return error_response(error)
