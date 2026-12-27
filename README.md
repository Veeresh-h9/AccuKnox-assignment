# Wisecow — containerization and operations assessment

An AI-assisted implementation prepared for the AccuKnox DevOps trainee assessment; review and understand the code before discussing it in an interview. This is an educational project, not a claim of prior professional deployment.

## Design

The provided Apache-2.0-licensed [Wisecow](https://github.com/nyrahul/wisecow) shell source is preserved under `upstream/wisecow.sh` with its original license. The container's Python HTTP adapter retains the original `fortune` → `cowsay` output and port 4499 while replacing the single-request netcat/FIFO loop with a threaded HTTP server, correct response framing, HTML escaping, a health endpoint, and native TLS. It intentionally requires no external Python packages.

- Docker: non-root UID 10001; Debian slim; only fortune/cowsay dependencies.
- Kubernetes: two replicas, resource limits, read-only filesystem, startup-independent readiness and liveness checks, a TLS Secret, and ClusterIP service on 443.
- HTTPS: application loads certificate and key from a mounted Kubernetes secret; minimum TLS 1.2. The CI client validates the certificate.
- CI/CD: tests, builds, deploys to a disposable Kind cluster, verifies HTTPS and app output, and pushes SHA-tagged images to GHCR for repository pushes. On main, optional persistent-cluster deployment runs after the image is pushed.

## Run locally

Requires Docker.

```bash
docker build -t wisecow:local .
docker run --rm -p 4499:4499 wisecow:local
# Separate terminal:
curl --fail http://localhost:4499/
python3 scripts/application_health.py http://localhost:4499/healthz
```

## Deploy to Kubernetes with TLS (local demonstration)

Requires Docker, Kind, kubectl, and OpenSSL. Use a trusted production certificate instead of the example self-signed certificate for real deployments. TLS files must never be committed.

```bash
docker build -t wisecow:local .
kind create cluster --name wisecow
kind load docker-image wisecow:local --name wisecow
mkdir -p .tls && chmod 700 .tls
openssl req -x509 -newkey rsa:2048 -nodes -days 1 \
  -subj '/CN=localhost' -addext 'subjectAltName=DNS:localhost' \
  -keyout .tls/tls.key -out .tls/tls.crt
kubectl apply -f k8s/namespace.yaml
kubectl -n wisecow create secret tls wisecow-tls \
  --cert .tls/tls.crt --key .tls/tls.key --dry-run=client -o yaml | kubectl apply -f -
kubectl apply -f k8s/deployment.yaml -f k8s/service.yaml
kubectl -n wisecow rollout status deployment/wisecow --timeout=180s
kubectl -n wisecow port-forward service/wisecow 8443:443
```

In another terminal:

```bash
curl --fail --cacert .tls/tls.crt https://localhost:8443/
python3 scripts/application_health.py https://localhost:8443/healthz --ca-file .tls/tls.crt
```

The Service is accessible within the cluster and via port-forward. For external access, configure an appropriate LoadBalancer or ingress and DNS with a trusted certificate. Do not disable TLS verification.

Cleanup: `kind delete cluster --name wisecow`.

## CI/CD

The workflow is `.github/workflows/ci-cd.yml`. It uses the GitHub token with package write permission to push the image to GHCR. The application is deployed to a disposable Kind cluster and validated in the same run. Public repo visibility is not automatically equivalent to GHCR package visibility: set the package public or configure an image pull secret for the target cluster.

For **optional persistent deployment**, provision the `wisecow` namespace, `wisecow-tls` secret and a least-privilege service account with access only to manage the relevant Deployment and Service in that namespace. Store the base64 encoding of its kubeconfig as a repository Actions secret `KUBE_CONFIG_B64` and ensure the target API is reachable from the runner. On pushes to main, the workflow deploys the immutable image tag and verifies rollout. No cloud cluster, credentials, DNS, or certificates are committed. Rotate TLS secrets and restart deployment pods as appropriate.

## Problem 2 — System health monitoring

```bash
python3 scripts/system_health.py --cpu 80 --memory 80 --disk 85 --processes 300 --path / --log-file /tmp/wisecow-health.log
```

Samples /proc/stat across an interval, uses MemAvailable, measures disk usage, and counts visible processes. Alerts on threshold breaches with JSON metrics and console/file logging. Exit 0: OK; 1: threshold breached; 2: monitoring error. Intended for Linux; adjustable thresholds and path.

## Problem 2 — Application health checker

```bash
python3 scripts/application_health.py https://example.com --timeout 5 --attempts 3 --interval 2
```

Checks HTTP(S), verifies certificate trust by default, follows normal redirects, reports status and latency. HTTP 2xx is up; HTTP errors, DNS failures, timeout and invalid certificates are down. A private CA can be supplied with `--ca-file`. Exit 0 on successful attempt, 1 if all attempts fail.

## Verification

```bash
python3 -m unittest discover -s tests -v
```

Local tests exercise HTTP status handling, escaped cow output (mocked commands), actual TLS with a temporary self-signed cert, and system metric/threshold parsing. A real Linux monitoring invocation was also tested. Docker, kubectl and Kind were unavailable in the local preparation environment, so the CI workflow is configured to perform the container and Kubernetes integration verification on GitHub. Do not claim a successful cluster deployment unless the Actions run confirms it.

## Attribution

Upstream Wisecow is by nyrahul, Apache-2.0. This repository preserves the upstream script and license. The Python adapter and operations examples are modifications for the assessment.
