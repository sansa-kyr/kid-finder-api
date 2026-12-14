import os
import time
import re
import requests

from flask import Blueprint, jsonify, request
from threading import Lock
from pyproj import Transformer
from functools import lru_cache

sgis = Blueprint("sgis", __name__)

BASE_URL = "https://sgisapi.mods.go.kr/OpenAPI3"
YEAR = "2025"

TOKEN = None
TOKEN_EXPIRES = 0
TOKEN_LOCK = Lock()

transformer = Transformer.from_crs(
    "EPSG:5179",
    "EPSG:4326",
    always_xy=True
)


def get_token():

    global TOKEN, TOKEN_EXPIRES

    with TOKEN_LOCK:

        if TOKEN and time.time() < TOKEN_EXPIRES:
            return TOKEN

        key = os.getenv("SGIS_CONSUMER_KEY", "").strip()
        secret = os.getenv("SGIS_CONSUMER_SECRET", "").strip()

        if not key or not secret:
            raise RuntimeError("SGIS 환경변수 누락")

        response = requests.get(
            BASE_URL + "/auth/authentication.json",
            params={
                "consumer_key": key,
                "consumer_secret": secret
            },
            timeout=15
        )

        response.raise_for_status()
        data = response.json()

        if str(data.get("errCd")) != "0":
            raise RuntimeError("SGIS 인증 실패")

        TOKEN = data["result"]["accessToken"]
        TOKEN_EXPIRES = time.time() + 10800

        return TOKEN


def sgis_request(path, params):

    global TOKEN_EXPIRES

    for attempt in range(2):

        response = requests.get(
            BASE_URL + path,
            params={
                **params,
                "accessToken": get_token()
            },
            timeout=25
        )

        response.raise_for_status()
        data = response.json()

        if str(data.get("errCd")) == "0":
            return data

        if str(data.get("errCd")) == "-401" and attempt == 0:
            TOKEN_EXPIRES = 0
            continue

        raise RuntimeError(
            "SGIS 응답 오류: " + str(data.get("errCd"))
        )


def convert_coordinates(coords):

    if not coords:
        return coords

    if isinstance(coords[0], (int, float)):

        x, y = coords[:2]

        if -180 <= x <= 180 and -90 <= y <= 90:
            return [x, y]

        lon, lat = transformer.transform(x, y)

        return [lon, lat]

    return [
        convert_coordinates(item)
        for item in coords
    ]


def normalize_address(address):

    replacements = {
        "전라북도": "전북특별자치도",
        "강원도": "강원특별자치도",
        "제주도": "제주특별자치도"
    }

    for old, new in replacements.items():
        address = address.replace(old, new)

    return re.sub(r"\s+", " ", address).strip()


@lru_cache(maxsize=128)
def get_stage(code=""):

    params = {"pg_yn": "0"}

    if code:
        params["cd"] = code

    data = sgis_request(
        "/addr/stage.json",
        params
    )

    return data.get("result", [])


def resolve_region(address):

    address = normalize_address(address)
    remaining = address
    code = ""
    names = []

    for level in range(3):

        regions = get_stage(code)

        matches = []

        for region in regions:

            name = str(
                region.get("addr_name", "")
            ).strip()

            if not name:
                continue

            if (
                remaining == name
                or remaining.startswith(name + " ")
            ):
                matches.append(region)

        if not matches:
            break

        region = max(
            matches,
            key=lambda item: len(item["addr_name"])
        )

        name = region["addr_name"]
        code = str(region["cd"])

        names.append(name)

        remaining = remaining[len(name):].strip()

        if not remaining:
            break

    if not code:
        return None

    return {
        "code": code,
        "name": " ".join(names),
        "remaining": remaining
    }


@lru_cache(maxsize=128)
def get_boundary(code):

    data = sgis_request(
        "/boundary/hadmarea.geojson",
        {
            "year": YEAR,
            "adm_cd": code,
            "low_search": "0"
        }
    )

    features = []

    for feature in data.get("features", []):

        geometry = feature.get("geometry", {})

        if geometry.get("type") not in (
            "Polygon",
            "MultiPolygon"
        ):
            continue

        features.append({
            "type": "Feature",
            "properties": {
                "adm_cd": code,
                "adm_nm": feature.get(
                    "properties", {}
                ).get("adm_nm", "")
            },
            "geometry": {
                "type": geometry["type"],
                "coordinates": convert_coordinates(
                    geometry["coordinates"]
                )
            }
        })

    return {
        "type": "FeatureCollection",
        "features": features
    }


@sgis.route("/api/sgis/status", methods=["GET"])
def sgis_status():

    try:

        get_token()

        return jsonify({
            "success": True,
            "source": "SGIS",
            "message": "SGIS API 연결 성공",
            "boundaryYear": YEAR
        })

    except Exception:

        return jsonify({
            "success": False,
            "error": "SGIS API 인증 실패"
        }), 502


@sgis.route("/api/sgis/boundary", methods=["GET"])
def sgis_boundary():

    address = request.args.get(
        "address", ""
    ).strip()

    if not address or len(address) > 150:

        return jsonify({
            "success": False,
            "error": "올바른 주소를 입력하세요."
        }), 400

    try:

        region = resolve_region(address)

        if not region:

            return jsonify({
                "success": False,
                "error": "행정구역을 확인하지 못했습니다."
            }), 404

        boundary = get_boundary(region["code"])

        if not boundary["features"]:

            return jsonify({
                "success": False,
                "error": "행정구역 경계 정보가 없습니다."
            }), 404

        return jsonify({
            "success": True,
            "source": "SGIS",
            "year": YEAR,
            "region": region["name"],
            "admCode": region["code"],
            "approximate": bool(region["remaining"]),
            "geojson": boundary
        })

    except Exception:

        return jsonify({
            "success": False,
            "error": "SGIS 경계 조회에 실패했습니다."
        }), 502
