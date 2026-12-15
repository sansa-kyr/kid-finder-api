import os,json,re
from urllib.parse import urlsplit
from flask import Blueprint,request,jsonify
from pywebpush import webpush

push_api=Blueprint("push_api",__name__)
REGIONS=set("서울 부산 대구 인천 광주 대전 울산 세종 경기 강원 충북 충남 전북 전남 경북 경남 제주".split())

@push_api.get("/api/push/key")
def key():
    k=os.getenv("VAPID_PUBLIC_KEY")
    return jsonify(publicKey=k) if k else (jsonify(success=False),503)

@push_api.post("/api/push/subscribe")
def subscribe():
    d=request.get_json(silent=True)
    try:
        s=d["subscription"]
        region=d["region"]
        u=urlsplit(s["endpoint"])
        host=u.hostname or ""
        assert u.scheme=="https" and host in ("fcm.googleapis.com","updates.push.services.mozilla.com","web.push.apple.com") and not u.username and not u.password and u.port in (None,443)
        assert len(s["endpoint"])<2048 and region in REGIONS
        assert all(re.fullmatch(r"[A-Za-z0-9_-]{16,100}",s["keys"][k]) for k in ("auth","p256dh"))
    except (AssertionError,KeyError,TypeError,ValueError):
        return jsonify(success=False),400
    try:
        webpush(subscription_info=s,data=json.dumps({"body":region+" 관심 지역 테스트 알림입니다. 실제 실종 경보가 아닙니다."},ensure_ascii=False),vapid_private_key=os.environ["VAPID_PRIVATE_KEY"],vapid_claims={"sub":os.environ["VAPID_SUBJECT"]},ttl=60,timeout=10)
    except Exception:
        return jsonify(success=False,error="테스트 알림 전송 실패"),502
    return jsonify(success=True,demo=True)

@push_api.post("/api/push/unsubscribe")
def unsubscribe():
    return jsonify(success=True)
