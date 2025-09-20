import json, os
from fastapi import APIRouter
import boto3

router = APIRouter()
S3_BUCKET = os.environ["S3_BUCKET"]
S3_REGION = os.environ.get("AWS_REGION", "us-east-1")
s3 = boto3.client("s3", region_name=S3_REGION)

def list_asset_metadata(project_id: str):
    prefix = f"projects/{project_id}/assets/"
    pager = s3.get_paginator("list_objects_v2")
    metas = []
    for page in pager.paginate(Bucket=S3_BUCKET, Prefix=prefix):
        for obj in page.get("Contents", []):
            if obj["Key"].endswith("metadata.json"):
                body = s3.get_object(Bucket=S3_BUCKET, Key=obj["Key"])["Body"].read()
                metas.append(json.loads(body))
    metas.sort(key=lambda m: m.get("upload_id",""), reverse=True)
    return metas

@router.get("/projects/{project_id}")
def project_dashboard(project_id: str):
    items = list_asset_metadata(project_id)
    for m in items:
        thumb_key = m["frames_prefix"] + "/frame0001.png"
        m["thumb_url"] = s3.generate_presigned_url("get_object", Params={"Bucket": S3_BUCKET, "Key": thumb_key}, ExpiresIn=3600)
    return {"project_id": project_id, "items": items}
