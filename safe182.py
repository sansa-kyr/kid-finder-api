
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
            "error": "환경변수가 설정되지 않았습니다."
        }), 500

    payload = {
        "esntlId": api_id,
        "authKey": api_key,
        "rowSize": "1",
        "page": "1"
    }

    headers = {
        "Content-Type": "application/x-www-form-urlencoded",
        "Accept": "application/json"
    }

    try:
        response = requests.post(
            API_URL,
            data=payload,
            headers=headers,
            timeout=30,
            allow_redirects=False
        )

        content_type = response.headers.get(
            "Content-Type", ""
        )

        diagnostics = {
            "upstreamStatus": response.status_code,
            "contentType": content_type,
            "responseLength": len(response.content),
            "redirect": response.is_redirect
        }

        try:
            result = response.json()

        except ValueError:
            body = response.text.strip().lower()

            from html import unescape
            import re

            title = re.search(
                    r"<title[^>]*>(.*?)</title>",
                    response.text,
                    re.IGNORECASE | re.DOTALL
                )

            print(
                    "SAFE182 PAGE TITLE:",
                    unescape(title.group(1)).strip()[:150]
                    if title else "제목 없음",
                    flush=True
                )

            if not body:
                response_format = "empty"
            elif body.startswith("<"):
                response_format = "HTML or XML"
            else:
                response_format = "plain text or invalid JSON"

            return jsonify({
                "success": False,
                "error": "JSON이 아닌 응답을 받았습니다.",
                "responseFormat": response_format,
                **diagnostics
            }), 502

        if not isinstance(result, dict):
            return jsonify({
                "success": False,
                "error": "예상하지 못한 응답 구조",
                **diagnostics
            }), 502

        if str(result.get("result")) != "00":
            return jsonify({
                "success": False,
                "error": "경찰청 API 요청 실패",
                "resultCode": result.get("result"),
                **diagnostics
            }), 502

        return jsonify({
            "success": True,
            "source": "경찰청 안전Dream",
            "totalCount": result.get("totalCount"),
            "message": "경찰청 API 연결 성공"
        })

    except requests.RequestException as e:

        return jsonify({
            "success": False,
            "error": "경찰청 API 통신 오류",
            "errorType": type(e).__name__
        }), 502
