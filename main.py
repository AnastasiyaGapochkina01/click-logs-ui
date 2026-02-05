import os
from fastapi import FastAPI, Request, Query
from fastapi.templating import Jinja2Templates
from fastapi.staticfiles import StaticFiles
from fastapi.responses import HTMLResponse
import clickhouse_connect
from typing import Optional
from datetime import datetime

app = FastAPI(title="ClickHouse Logs UI")
app.mount("/static", StaticFiles(directory="static"), name="static")
templates = Jinja2Templates(directory="templates")

def get_client():
    return clickhouse_connect.get_client(
        host=os.getenv('CLICKHOUSE_HOST', 'localhost'),
        port=int(os.getenv('CLICKHOUSE_PORT', 8123)),
        database=os.getenv('CLICKHOUSE_DB', 'fenderdb'),
        username=os.getenv('CLICKHOUSE_USER', 'default'),
        password=os.getenv('CLICKHOUSE_PASSWORD', '')
    )

@app.get("/", response_class=HTMLResponse)
async def logs_view(
    request: Request,
    status: Optional[int] = Query(200),
    service: Optional[str] = Query("payment"),
    limit: int = Query(50, le=200),
    offset: int = Query(0)
):
    client = get_client()
    params = {"status": status, "service": f"%{service}%", "limit": limit, "offset": offset}
    query = """
    SELECT * FROM payment_logs
    WHERE (status = %(status)s OR %(status)s = 0)
      AND service LIKE %(service)s
    ORDER BY log_time DESC
    LIMIT %(limit)s OFFSET %(offset)s
    """
    logs = client.query_df(query, parameters=params).to_dict('records')

    count_query = "SELECT COUNT(*) as total FROM payment_logs WHERE service LIKE %(service)s"
    total = client.query_df(count_query, parameters={"service": f"%{service}%"}).iloc[0]['total']

    stats_query = "SELECT COUNT(DISTINCT client_ip) as unique_ips FROM payment_logs"
    unique_ips = client.query_df(stats_query).iloc[0]['unique_ips']

    return templates.TemplateResponse("index.html", {
        "request": request, "logs": logs, "total": total, "unique_ips": unique_ips,
        "status": status, "service": service, "limit": limit, "offset": offset
    })