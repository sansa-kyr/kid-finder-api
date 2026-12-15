import os
import requests
from functools import lru_cache
from flask import Blueprint, jsonify, request

juso = Blueprint("juso", __name__)

JUSO_URL = "https://business.juso.go.kr/addrlink/addrLinkApi.do"


@lru_cache(maxsize=256)
def search_address(keyword):
    key = os.environ.get("JUSO_CONFIRM_KEY")

    if not key:
        raise RuntimeError("JUSO_CONFIRM_KEY is missing")

    response = requests.get(
        JUSO_URL,
        params={
            "confmKey": key,
            "currentPage": 1,
            "countPerPage": 100,
            "keyword": keyword,
            "resultType": "json"
        },
        timeout=15
    )

    response.raise_for_status()

    results = response.json()["results"]
    common = results["common"]

    if str(common.get("errorCode")) != "0":
        raise RuntimeError(
            "JUSO API error: " + str(common.get("errorCode"))
        )

    return results


def resolve_address(address):
    results = search_address(address)
    rows = results.get("juso") or []

    if not rows:
        return address

    if int(results["common"]["totalCount"]) > len(rows):
        return address

    regions = set()

    for row in rows:
        parts = [
            row.get("siNm", ""),
            row.get("sggNm", ""),
            row.get("emdNm", "")
        ]

        region = " ".join(
            part for part in parts if part
        )

        if region:
            regions.add(region)

    if len(regions) == 1:
        return regions.pop()

    return address


@juso.route("/api/juso/status", methods=["GET"])
def juso_status():
    try:
        search_address("서울특별시 종로구 세종대로 209")

        return jsonify({
            "success": True,
            "source": "도로명주소 API",
            "message": "도로명주소 API 연결 성공"
        })

    except Exception:
        return jsonify({
            "success": False,
            "message": "도로명주소 API 연결 실패"
        }), 502


@juso.route("/api/juso/search", methods=["GET"])
def juso_search():
    address = request.args.get("address", "").strip()

    if not address or len(address) > 150:
        return jsonify({
            "success": False,
            "message": "주소를 확인해 주세요."
        }), 400

    try:
        region = resolve_address(address)

        return jsonify({
            "success": True,
            "address": address,
            "region": region,
            "resolved": region != address
        })

    except Exception:
        return jsonify({
            "success": False,
            "message": "주소 조회 실패"
        }), 502
