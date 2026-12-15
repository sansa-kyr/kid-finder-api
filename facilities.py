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

import xml.etree.ElementTree as ET

@lru_cache(maxsize=64)
def extra_lookup(kind, region, bucket):
    key=os.environ["DATA_GO_KR_API_KEY"] if kind!="welfare" else os.environ["VWORLD_API_KEY"]
    if kind=="welfare":
        r=requests.get("https://api.vworld.kr/req/data",params={"service":"data","request":"GetFeature","data":"LT_P_MGPRTFC","key":key,"domain":"https://kid-finder.naru.pub","format":"json","geomFilter":"BOX(124,32,132,39)","size":1,"geometry":"false","attribute":"false"},timeout=20)
        r.raise_for_status()
        d=r.json()["response"]
        if d.get("status")!="OK": raise ValueError("upstream")
        return {"success":True,"list":[],"notice":"아동복지시설 상담 및 안내: 보건복지상담센터 129. 보호시설 위치는 제공하지 않습니다."}
    url="https://apis.data.go.kr/1383000/gmis/teenRAreaServiceV2/getTeenRAreaListV2" if kind=="youth" else "https://apis.data.go.kr/B552657/ErmctInfoInqireService/getEgytListInfoInqire"
    params={"serviceKey":key,"pageNo":1,"numOfRows":100}
    if kind=="emergency": params["Q0"]=region
    r=requests.get(url,params=params,timeout=20)
    r.raise_for_status()
    try:
        d=r.json()["response"]
        if str(d["header"]["resultCode"]) not in ("00","0"): raise ValueError("upstream")
        rows=d["body"].get("items") or []
        if isinstance(rows,dict): rows=rows.get("item",[])
        if isinstance(rows,dict): rows=[rows]
    except requests.exceptions.JSONDecodeError:
        root=ET.fromstring(r.content)
        if root.findtext(".//resultCode") not in ("00","0"): raise ValueError("upstream")
        rows=[{c.tag:c.text for c in x} for x in root.findall(".//item")]
    if kind=="youth":
        return {"success":True,"list":[],"notice":"청소년쉼터 이용 및 상담 안내: 청소년전화 1388. 보호시설 상세 위치는 제공하지 않습니다."}
    return {"success":True,"list":[{"name":x.get("dutyName"),"address":x.get("dutyAddr"),"phone":x.get("dutyTel3") or x.get("dutyTel1"),"lat":x.get("wgs84Lat"),"lng":x.get("wgs84Lon")} for x in rows if x.get("dutyName")],"notice":"응급 상황은 119에 연락하세요. 수용 가능 여부는 별도 확인이 필요합니다."}

@facilities.get("/api/facilities/<kind>")
def extra_facilities(kind):
    region=request.args.get("region","").strip()
    if kind not in ("youth","welfare","emergency") or not region or len(region)>30:
        return jsonify(success=False,error="잘못된 조회 조건"),400
    try:
        return jsonify(extra_lookup(kind,region if kind=="emergency" else "all",int(time.time()//1800)))
    except Exception:
        return jsonify(success=False,error="시설 API 조회 실패"),502
