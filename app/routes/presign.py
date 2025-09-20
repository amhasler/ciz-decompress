import os, time
from fastapi import APIRouter
import boto3

router = APIRouter(prefix="/api")

S3_BUCKET = os.environ["S3_BUCKET"]
S3_REGION = os.environ.get("AWS_REGION", "us-east-1")
s3 = boto3.client("s3", region_name=S3_REGION)

@router.get("/presign")
def presign(project_id: str, filename: str, content_type: str = "application/octet-stream"):
    key = f"projects/{project_id}/uploads/${{filename}}"
    fields = {"Content-Type": content_type}
    conditions = [
        {"Content-Type": content_type},
        ["starts-with", "$key", f"projects/{project_id}/uploads/"],
        ["content-length-range", 0, 1024*1024*1024]
    ]
    post = s3.generate_presigned_post(
        Bucket=S3_BUCKET, Key=key, Fields=fields, Conditions=conditions, ExpiresIn=600
    )
    return {"url": post["url"], "fields": post["fields"], "key_template": key, "expires": int(time.time())+600}
