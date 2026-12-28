import json
import logging
import time
import uuid

logger=logging.getLogger("taskforge.operations")

class JsonFormatter(logging.Formatter):
    def format(self,record):
        return json.dumps({"level":record.levelname,"message":record.getMessage(),**getattr(record,"fields",{})},default=str)

class RequestMetricsMiddleware:
    def __init__(self,get_response): self.get_response=get_response
    def __call__(self,request):
        request_id=uuid.uuid4().hex;start=time.monotonic();response=self.get_response(request)
        match=getattr(request,"resolver_match",None)
        logger.info("http_request",extra={"fields":{"request_id":request_id,"route":match.view_name if match else "unmatched","method":request.method,"status":response.status_code,"duration_ms":round((time.monotonic()-start)*1000,1)}})
        response["X-Request-ID"]=request_id
        return response

import re
import logging


class DriveCallbackLogFilter(logging.Filter):

    def filter(self, record):
        message = record.getMessage()

        redacted = re.sub(
            r"(/workspace/ai/drive/callback/)\?[^\s\"]*",
            r"\1?[REDACTED]",
            message,
        )

        if redacted != message:
            record.msg = redacted
            record.args = ()

        return True