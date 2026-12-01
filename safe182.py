
import os
import requests

from flask import Blueprint, jsonify
from dotenv import load_dotenv

load_dotenv()

safe182 = Blueprint("safe182", __name__)

API_URL = (
    "https://www.safe182.go.kr"
    "/api/lcm/findChildList.do"
)


@safe182.route("/api/safe182/status", methods=["GET"])
def safe182_status():

    api_id = os.getenv("SAFE182_ID", "").strip()
    api_key = os.getenv("SAFE182_AUTH_KEY", "").strip()

    if not api_id or not api_key:
        return jsonify({
            "success": False,
            "error": "경찰청 API 환경변수가 설정되지 않았습니다."
        }), 500

    payload = {
        "esntlId": api_id,
        "authKey": api_key,
        "rowSize": "1",
        "page": "1"
    }

    try:
        response = requests.post(
            API_URL,
            data=payload,
            timeout=30,
            allow_redirects=False
        )

        response.raise_for_status()
        result = response.json()

        if str(result.get("result")) != "00":
            return jsonify({
                "success": False,
                "error": "경찰청 API 요청 실패",
                "resultCode": result.get("result")
            }), 502

        return jsonify({
            "success": True,
            "source": "경찰청 안전Dream",
            "totalCount": result.get("totalCount"),
            "message": "경찰청 API 연결 성공"
        })

    except (requests.RequestException, ValueError) as e:
        print(
            "SAFE182 ERROR:",
            type(e).__name__,
            flush=True
        )

        return jsonify({
            "success": False,
            "error": "경찰청 API 통신 오류",
            "errorType": type(e).__name__
        }), 502
