import os
import re
import time
import base64
import requests

from flask import Blueprint, jsonify, request
from dotenv import load_dotenv
from pathlib import Path
from threading import Lock

load_dotenv(
    Path(__file__).resolve().parent / ".env"
)

safe182 = Blueprint("safe182", __name__)

URL = "https://www.safe182.go.kr/api/lcm/findChildList.do"

CACHE = {}
CACHE_LOCK = Lock()
CACHE_TTL = 60
MAX_CACHE = 32
ROW_SIZE = 12


def get_credentials():

    api_id = os.getenv("SAFE182_ID", "").strip()
    api_key = os.getenv("SAFE182_AUTH_KEY", "").strip()

    if not api_id or not api_key:
        raise ValueError("경찰청 API 환경변수를 확인하세요.")

    return api_id, api_key


def call_safe182(params):

    api_id, api_key = get_credentials()

    data = {
        "esntlId": api_id,
        "authKey": api_key,
        **params
    }

    response = requests.post(
        URL,
        data=data,
        timeout=30,
        allow_redirects=False
    )

    response.raise_for_status()

    result = response.json()

    if not isinstance(result, dict):
        raise ValueError("잘못된 API 응답입니다.")

    return result


def api_error(result):

    code = str(result.get("result", ""))

    messages = {
        "99": "경찰청 API 인증 또는 요청 오류입니다.",
        "80": "경찰청 API 일일 조회 한도를 초과했습니다."
    }

    return jsonify({
        "success": False,
        "resultCode": code,
        "error": messages.get(
            code,
            "경찰청 API 조회에 실패했습니다."
        )
    }), 502


def normalize_photo(item):

    photo = item.get("tknphoto")

    if not isinstance(photo, str):
        return None

    photo = re.sub(r"\s+", "", photo)

    if photo.startswith("data:image/"):
        photo = photo.split(",", 1)[-1]

    if len(photo) > 2000000:
        return None

    try:
        raw = base64.b64decode(
            photo,
            validate=True
        )

    except Exception:
        return None

    if raw.startswith(b"\xff\xd8\xff"):
        mime = "jpeg"

    elif raw.startswith(b"\x89PNG\r\n\x1a\n"):
        mime = "png"

    elif (
        raw.startswith(b"RIFF")
        and raw[8:12] == b"WEBP"
    ):
        mime = "webp"

    else:
        return None

    return f"data:image/{mime};base64,{photo}"


def normalize_item(item):

    fields = [
        "nm",
        "age",
        "ageNow",
        "sexdstnDscd",
        "occrde",
        "occrAdres",
        "alldressingDscd",
        "writngTrgetDscd"
    ]

    result = {}

    for field in fields:

        value = item.get(field)

        if isinstance(value, (str, int, float)):
            result[field] = value
        else:
            result[field] = None

    result["photo"] = normalize_photo(item)

    return result


@safe182.route(
    "/api/safe182/status",
    methods=["GET"]
)
def safe182_status():

    try:

        result = call_safe182({
            "rowSize": "1",
            "page": "1"
        })

        if str(result.get("result")) != "00":
            return api_error(result)

        return jsonify({
            "success": True,
            "source": "경찰청 안전Dream",
            "totalCount": result.get("totalCount"),
            "message": "경찰청 API 연결 성공"
        })

    except Exception:

        return jsonify({
            "success": False,
            "error": "경찰청 API 연결에 실패했습니다."
        }), 502


@safe182.route(
    "/api/safe182/search",
    methods=["GET"]
)
def safe182_search():

    try:

        page = int(
            request.args.get("page", "1")
        )

        if not 1 <= page <= 1000:
            raise ValueError

    except ValueError:

        return jsonify({
            "success": False,
            "error": "잘못된 페이지 번호입니다."
        }), 400

    name = request.args.get(
        "nm", ""
    ).strip()[:10]

    gender = request.args.get(
        "sexdstnDscd", ""
    ).strip()

    address = request.args.get(
        "occrAdres", ""
    ).strip()[:100]

    if gender not in ("", "1", "2"):

        return jsonify({
            "success": False,
            "error": "잘못된 성별 검색 조건입니다."
        }), 400

    cache_key = (
        page,
        name,
        gender,
        address
    )

    now = time.monotonic()

    with CACHE_LOCK:

        cached = CACHE.get(cache_key)

        if cached and now - cached[0] < CACHE_TTL:
            return jsonify(cached[1])

    params = {
        "rowSize": str(ROW_SIZE),
        "page": str(page),
        "writngTrgetDscds": [
            "010",
            "061"
        ]
    }

    if name:
        params["nm"] = name

    if gender:
        params["sexdstnDscd"] = gender

    if address:
        params["occrAdres"] = address

    try:

        result = call_safe182(params)

        if str(result.get("result")) != "00":
            return api_error(result)

        raw_list = result.get("list", [])

        if not isinstance(raw_list, list):
            raise ValueError("잘못된 목록 형식입니다.")

        items = [
            normalize_item(item)
            for item in raw_list
            if isinstance(item, dict)
        ]

        total = int(
            result.get("totalCount", 0) or 0
        )

        output = {
            "success": True,
            "source": "경찰청 안전Dream",
            "page": page,
            "rowSize": ROW_SIZE,
            "totalCount": total,
            "list": items
        }

        with CACHE_LOCK:

            expired = [
                key
                for key, value in CACHE.items()
                if now - value[0] >= CACHE_TTL
            ]

            for key in expired:
                CACHE.pop(key, None)

            if len(CACHE) >= MAX_CACHE:
                oldest = min(
                    CACHE,
                    key=lambda k: CACHE[k][0]
                )

                CACHE.pop(oldest, None)

            CACHE[cache_key] = (
                time.monotonic(),
                output
            )

        return jsonify(output)

    except requests.Timeout:

        return jsonify({
            "success": False,
            "error": "경찰청 서버 응답 시간이 초과되었습니다."
        }), 504

    except Exception:

        return jsonify({
            "success": False,
            "error": "실종 아동 정보를 불러오지 못했습니다."
        }), 502
