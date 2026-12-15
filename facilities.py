import os
import requests
from flask import Blueprint, jsonify, request
from functools import lru_cache
import time

facilities = Blueprint("facilities", __name__)
@lru_cache(maxsize=64)
def centers(region, page, bucket):
    r = requests.get("https://api.data.go.kr/openapi/tn_pubr_public_local_child_center_api", params={"serviceKey":os.environ["DATA_GO_KR_API_KEY"],"pageNo":page,"numOfRows":100,"type":"json","CTPV_NM":region}, timeout=20)
    r.raise_for_status()
    d=r.json()["response"]
    if str(d["header"]["resultCode"]) not in ("00","0"):
        raise ValueError("upstream")
    b=d["body"]
    rows=b.get("items") or []
    if isinstance(rows,dict): rows=rows.get("item",[])
    if isinstance(rows,dict): rows=[rows]
    return {"success":True,"totalCount":b.get("totalCount",len(rows)),"list":[{"name":x.get("CNTR_NM"),"address":x.get("LCTN_ROAD_NM") or x.get("LCTN_LOTNO_ADDR"),"phone":x.get("TELNO"),"lat":x.get("LAT"),"lng":x.get("LOT")} for x in rows]}
@facilities.get("/api/facilities/centers")
def center_list():
    region=request.args.get("region","").strip()
    if not region or len(region)>30: return jsonify(success=False,error="지역을 선택하세요"),400
    try:
        page=max(1,min(100,int(request.args.get("page",1))))
        return jsonify(centers(region,page,int(time.time()//1800)))
    except Exception:
        return jsonify(success=False,error="지역아동센터 조회 실패"),502
