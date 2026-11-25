"""Bounded historical civilian environmental browse imagery; not reflectance measurements."""
import json, hashlib, urllib.request, urllib.parse, tempfile, pathlib
import numpy as np
import rasterio
from rasterio.io import MemoryFile
from rasterio.transform import from_bounds
from rasterio.shutil import copy
from concurrent.futures import ThreadPoolExecutor
BASE="https://gibs.earthdata.nasa.gov/wms/epsg4326/best/wms.cgi"
LAYER="MODIS_Terra_CorrectedReflectance_TrueColor"
DATE="2024-07-15"
REGIONS={"UK":(-11,49,3,61),"US":(-125,25,-66,50)}
class NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self,*args,**kwargs):return None
def review(item):
    market,bbox=item
    result={"market":market,"layer":LAYER,"observation_date":DATE,"use":"HISTORICAL_REGIONAL_ENVIRONMENTAL_BROWSE_ONLY"}
    try:
        query=urllib.parse.urlencode({"SERVICE":"WMS","VERSION":"1.1.1","REQUEST":"GetMap","LAYERS":LAYER,"STYLES":"","FORMAT":"image/jpeg","SRS":"EPSG:4326","BBOX":",".join(map(str,bbox)),"WIDTH":512,"HEIGHT":256,"TIME":DATE})
        req=urllib.request.Request(BASE+"?"+query,headers={"User-Agent":"ELCC-regional-environmental-evaluation/1.0","Accept":"image/jpeg"})
        with urllib.request.build_opener(NoRedirect).open(req,timeout=15) as r:
            result["http"]=r.status
            assert r.headers.get_content_type()=="image/jpeg"
            raw=r.read(2_000_001)
        assert 1000<len(raw)<=2_000_000 and raw[:2]==bytes.fromhex("ffd8")
        with MemoryFile(raw) as mem,mem.open() as src:
            pixels=src.read()
            assert src.width==512 and src.height==256 and src.count==3
            assert pixels.dtype==np.uint8 and int(pixels.max())>int(pixels.min())
        with tempfile.TemporaryDirectory(prefix="elcc-public-browse-") as tmp:
            p=pathlib.Path(tmp)/"browse.tif"; c=pathlib.Path(tmp)/"browse.cog.tif"
            with rasterio.open(p,"w",driver="GTiff",width=512,height=256,count=3,dtype="uint8",crs="EPSG:4326",transform=from_bounds(*bbox,512,256)) as dst:dst.write(pixels)
            copy(p,c,driver="COG",compress="DEFLATE")
            with rasterio.open(c) as dst:
                assert np.array_equal(dst.read(),pixels)
                assert tuple(dst.bounds)==bbox and dst.tags(ns="IMAGE_STRUCTURE").get("LAYOUT")=="COG"
        result.update({"state":"REAL_BROWSE_RASTER_ROUNDTRIP_PASS","source_sha256":hashlib.sha256(raw).hexdigest(),"source_bytes":len(raw),"dimensions":[512,256,3],"pixel_parity":True,"cog_layout":True,"attribution":"NASA GIBS / ESDIS, Terra MODIS","science_grade_reflectance":False,"current_observation":False,"source_distribution_rights_reviewed":False})
    except Exception as e:result.update({"state":"HOLD","error_type":type(e).__name__,"http":getattr(e,"code",result.get("http")),"diagnostic":str(e)[:100]})
    return result
def main():
    with ThreadPoolExecutor(max_workers=2) as executor:
        results=list(executor.map(review,REGIONS.items()))
    print(json.dumps({"results":results,"original_runtime_updated":False,"data_exported":False,"asset_files_retained":False,"paid_compute":False},indent=2))
    return 0 if all(r["state"]=="REAL_BROWSE_RASTER_ROUNDTRIP_PASS" for r in results) else 2

if __name__=="__main__":
    if not __debug__:
        raise SystemExit("Run with assertions enabled")
    raise SystemExit(main())
