
import os
import requests

from flask import Blueprint, jsonify
from dotenv import load_dotenv
from pathlib import Path
from html import unescape
import re

load_dotenv(
    Path(__file__).resolve().parent / ".env"
)

safe182 = Blueprint("safe182", __name__)

URL = "https://www.safe182.go.kr/api/lcm/findChildList.do"


@safe182.route("/api/safe182/status", methods=["GET"])
def safe182_status():

    api_id = os.getenv("SAFE182_ID", "").strip()
    api_key = os.getenv("SAFE182_AUTH_KEY", "").strip()

    if not api_id or not api_key:
        return jsonify({
            "success": False,
            "error": "환경변수를 확인하세요."
        }), 500

    data = {
        "esntlId": api_id,
        "authKey": api_key,
        "rowSize": "1",
        "page": "1"
    }

    try:

        # 로컬에서 성공한 요청 방식과 동일하게 적용
        response = requests.post(
            URL,
            data=data,
            timeout=30,
            allow_redirects=False
        )

        diagnostics = {
            "upstreamStatus": response.status_code,
            "contentType": response.headers.get(
                "Content-Type", ""
            ),
            "responseLength": len(response.content),
            "idLength": len(api_id),
            "keyLength": len(api_key)
        }

        try:
            result = response.json()

        except ValueError:

            title = re.search(
                r"<title[^>]*>(.*?)</title>",
                response.text,
                re.IGNORECASE | re.DOTALL
            )

            page_title = (
                unescape(title.group(1)).strip()[:150]
                if title else "제목 없음"
            )

            page_title = page_title.replace(
                api_id, "[숨김]"
            ).replace(api_key, "[숨김]")

            return jsonify({
                "success": False,
                "error": "JSON 응답 수신 실패",
                "pageTitle": page_title,
                **diagnostics
            }), 502

        if not isinstance(result, dict):
            return jsonify({
                "success": False,
                "error": "잘못된 응답 구조"
            }), 502

        msg = str(result.get("msg", ""))
        msg = msg.replace(api_id, "[숨김]")
        msg = msg.replace(api_key, "[숨김]")

        if str(result.get("result")) == "00":

            return jsonify({
                "success": True,
                "source": "경찰청 안전Dream",
                "totalCount": result.get("totalCount"),
                "message": "경찰청 API 연결 성공"
            })

        return jsonify({
            "success": False,
            "resultCode": result.get("result"),
            "message": msg,
            **diagnostics
        }), 502

    except requests.RequestException as e:

        return jsonify({
            "success": False,
            "error": "경찰청 API 통신 오류",
            "errorType": type(e).__name__
        }), 502
