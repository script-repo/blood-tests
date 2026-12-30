use bytes::Bytes;
use http_body_util::{combinators::BoxBody, BodyExt, Full};
use hyper::body::Incoming;
use hyper::server::conn::http1;
use hyper::service::service_fn;
use hyper::{Request, Response, StatusCode, Uri};
use hyper_util::client::legacy::{connect::HttpConnector, Client};
use hyper_util::rt::{TokioExecutor, TokioIo};
use std::env;
use std::net::SocketAddr;
use std::sync::Arc;
use tokio::net::TcpListener;

type RespBody = BoxBody<Bytes, hyper::Error>;

fn full(s: &'static str) -> RespBody {
    Full::new(Bytes::from_static(s.as_bytes()))
        .map_err(|never| match never {})
        .boxed()
}

async fn handle(
    req: Request<Incoming>,
    client: Arc<Client<HttpConnector, Incoming>>,
    upstream: Arc<String>,
) -> Result<Response<RespBody>, hyper::Error> {
    if req.uri().path() == "/health" {
        return Ok(Response::builder()
            .status(StatusCode::OK)
            .body(full("ok\n"))
            .unwrap());
    }
    let path_and_query = req
        .uri()
        .path_and_query()
        .map(|pq| pq.as_str())
        .unwrap_or("/");
    let uri: Uri = format!("{}{}", upstream, path_and_query).parse().unwrap();
    let (mut parts, body) = req.into_parts();
    parts.uri = uri;
    parts.headers.remove(hyper::header::HOST);
    let out_req = Request::from_parts(parts, body);
    match client.request(out_req).await {
        Ok(resp) => {
            let (rparts, rbody) = resp.into_parts();
            Ok(Response::from_parts(rparts, rbody.boxed()))
        }
        Err(_) => Ok(Response::builder()
            .status(StatusCode::BAD_GATEWAY)
            .body(full("bad gateway\n"))
            .unwrap()),
    }
}

fn main() {
    let args: Vec<String> = env::args().collect();
    let mut upstream = "http://127.0.0.1:19000".to_string();
    let mut port: u16 = 18080;
    let mut workers: usize = 4;
    let mut i = 1;
    while i < args.len() {
        match args[i].as_str() {
            "--upstream" => { upstream = args[i + 1].clone(); i += 2; }
            "--port" => { port = args[i + 1].parse().unwrap(); i += 2; }
            "--workers" => { workers = args[i + 1].parse().unwrap(); i += 2; }
            _ => { i += 1; }
        }
    }

    let rt = tokio::runtime::Builder::new_multi_thread()
        .worker_threads(workers)
        .enable_all()
        .build()
        .expect("tokio rt");

    rt.block_on(async move {
        let addr: SocketAddr = format!("127.0.0.1:{}", port).parse().unwrap();
        let listener = TcpListener::bind(addr).await.expect("bind");
        let mut connector = HttpConnector::new();
        connector.set_nodelay(true);
        let client: Arc<Client<HttpConnector, Incoming>> = Arc::new(
            Client::builder(TokioExecutor::new())
                .pool_max_idle_per_host(2048)
                .build(connector),
        );
        let upstream = Arc::new(upstream);
        loop {
            let (stream, _) = match listener.accept().await {
                Ok(pair) => pair,
                Err(_) => continue,
            };
            let _ = stream.set_nodelay(true);
            let io = TokioIo::new(stream);
            let client = client.clone();
            let upstream = upstream.clone();
            tokio::spawn(async move {
                let svc = service_fn(move |req| handle(req, client.clone(), upstream.clone()));
                let _ = http1::Builder::new().serve_connection(io, svc).await;
            });
        }
    });
}
