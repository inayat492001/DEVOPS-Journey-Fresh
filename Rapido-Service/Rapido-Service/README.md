# Rapido Service — Kubernetes hands-on lab

Independent ride-booking learning demo, not affiliated with any ride-hailing company. It provides a functional form, simulated fare and booking ID. It does not dispatch rides, accept payments, store bookings or process real customer information.

## Requirements and architecture

- One Ubuntu EC2 instance with Docker, kubectl, kind and Helm.
- Recommended practice hardware: 2 vCPUs, 4 GiB RAM, 20–30 GiB disk. Instance and networking charges can apply.
- A Docker Hub account with two public repositories named `rapido-frontend` and `rapido-backend`. Public images must not contain secrets. If using private repos, configure an ImagePullSecret.
- Use a new kind cluster so you do not accidentally change an existing cluster.

```
Browser (outside AWS)
    |
EC2 public IP:8080  [security group]
    |
Docker port mapping: 8080 -> kind node:30080
    |
Traefik NodePort Service -> Traefik ingress controller
    |                              |
    /                              /api
    |                              |
rapido-frontend Service      rapido-backend Service
    |                              |
2 Nginx Pods                  2 Python API Pods
```

Ingress is a routing configuration. The Traefik Ingress Controller implements those rules. The ClusterIP Services give both deployments stable internal access; EndpointSlices keep track of ready Pod endpoints. The external entry point is the Traefik NodePort published through the kind node's Docker port mapping.

## 1. Transfer and prepare source code

Download the ZIP to your computer. If working on Windows, run this from PowerShell (replace your actual key path, ZIP path and instance public IPv4):

```powershell
scp -i "C:\path\your-key.pem" "C:\path\Rapido-Service.zip" ubuntu@EC2_PUBLIC_IP:~/
```

SSH into your EC2 Ubuntu instance. Run these commands there, not in local PowerShell:

```bash
sudo apt update
sudo apt install -y unzip curl
unzip Rapido-Service.zip
cd Rapido-Service
ls
```

Check prerequisites:

```bash
docker version
kubectl version --client
kind version
helm version
```

If Docker is not installed:

```bash
sudo apt install -y docker.io
sudo systemctl enable --now docker
sudo usermod -aG docker "$USER"
newgrp docker
docker ps
```

The Docker group has root-level access. Only add trusted users. Do not expose the Docker socket.

If kubectl or kind is missing, use the official installation docs linked at the end. A compatible pair is kind v0.33.0 and kubectl v1.37.0. If Helm is missing, download the official installation script, inspect it, and run it:

```bash
curl -fsSL -o /tmp/get_helm.sh https://raw.githubusercontent.com/helm/helm/main/scripts/get-helm-4
less /tmp/get_helm.sh
chmod 700 /tmp/get_helm.sh
/tmp/get_helm.sh
helm version
```

Press q to leave less. If a working compatible tool is already installed, reuse it.

## 2. Build Docker images

Create the two public Docker Hub repositories in your Docker Hub account first, then enter your real Docker Hub username:

```bash
read -rp "Docker Hub username: " DOCKERHUB_USERNAME
export DOCKERHUB_USERNAME
docker build -t "$DOCKERHUB_USERNAME/rapido-frontend:v1" ./frontend
docker build -t "$DOCKERHUB_USERNAME/rapido-backend:v1" ./backend
docker images
```

The frontend image serves HTML, CSS and JavaScript through Nginx on port 80. The backend image serves the Python HTTP API on 5000. This lightweight standard-library backend is intended for training, not production.

Optionally smoke-test the backend container locally:

```bash
docker run -d --name rapido-backend-test -p 127.0.0.1:5000:5000 "$DOCKERHUB_USERNAME/rapido-backend:v1"
curl http://127.0.0.1:5000/api/health
docker rm -f rapido-backend-test
```

## 3. Push images to Docker Hub

```bash
docker login
docker push "$DOCKERHUB_USERNAME/rapido-frontend:v1"
docker push "$DOCKERHUB_USERNAME/rapido-backend:v1"
```

Follow Docker Hub's interactive sign-in flow. Never paste a password or access token into source code or the chat. Check both repositories and the v1 tag on Docker Hub.

## 4. Create the kind cluster with external port mapping

The provided k8s/kind-config.yaml is important: it publishes EC2 host TCP port 8080 to port 30080 on the kind node. This mapping is configured when the node container is created. You cannot add it to an existing cluster with kubectl.

Ensure port 8080 is unused:

```bash
sudo ss -ltnp | grep ':8080 ' || true
kind get clusters
```

If 8080 is already in use by your own previous port-forward, stop that port-forward first. Otherwise choose another available host port in kind-config.yaml and update the URLs/security group accordingly. Do not delete an existing cluster.

```bash
kind create cluster --name rapido-lab --config k8s/kind-config.yaml
kubectl --context kind-rapido-lab get nodes
kubectl --context kind-rapido-lab get pods -A
```

Keep using the explicit context so commands do not accidentally deploy to another cluster.

## 5. Deploy frontend, backend and their internal Services

Check the username variable is set to your actual Docker Hub username. If you reconnected in a new shell, set it again.

```bash
echo "$DOCKERHUB_USERNAME"
test -n "$DOCKERHUB_USERNAME"
sed "s|DOCKERHUB_USER|$DOCKERHUB_USERNAME|g" k8s/app.yaml > /tmp/rapido-app.yaml
kubectl --context kind-rapido-lab apply -f /tmp/rapido-app.yaml
kubectl --context kind-rapido-lab -n rapido rollout status deployment/rapido-frontend --timeout=180s
kubectl --context kind-rapido-lab -n rapido rollout status deployment/rapido-backend --timeout=180s
kubectl --context kind-rapido-lab -n rapido get deployments,pods,svc
kubectl --context kind-rapido-lab -n rapido get endpointslices
```

Expected desired replicas: 2 frontend and 2 backend, with all four ready. Each Deployment has readiness and liveness probes. Services are ClusterIP, not exposed directly to the Internet.

For example:

```bash
kubectl --context kind-rapido-lab -n rapido get endpointslices -l kubernetes.io/service-name=rapido-backend
```

## 6. Install the Traefik Ingress Controller

The chart is installed with the values file and listens through a NodePort at 30080. The dashboard is not exposed. The commands select the intended cluster explicitly.

```bash
helm repo add traefik https://traefik.github.io/charts
helm repo update
helm upgrade --install traefik traefik/traefik \
  --kube-context kind-rapido-lab \
  --namespace traefik --create-namespace \
  -f k8s/traefik-values.yaml --wait --timeout 5m
kubectl --context kind-rapido-lab -n traefik get pods,svc
kubectl --context kind-rapido-lab get ingressclass
```

Expected: a Traefik Service of type NodePort with 80:30080/TCP and IngressClass named traefik. The chart may expose another internal NodePort for HTTPS; only port 30080 is mapped to the EC2 host by this project.

## 7. Create the Ingress

```bash
kubectl --context kind-rapido-lab apply -f k8s/ingress.yaml
kubectl --context kind-rapido-lab -n rapido get ingress
kubectl --context kind-rapido-lab -n rapido describe ingress rapido-ingress
```

Routes:
- /api -> rapido-backend:5000
- / -> rapido-frontend:80

The application uses relative URLs for the API, so the browser accesses the same origin (no separate backend public port or CORS configuration). The Ingress accepts requests without a specific host name for this IP-based lab. On kind, an Ingress ADDRESS may be empty or not externally routable. Verify actual traffic rather than relying only on that field.

Test on the EC2 instance:

```bash
curl -I http://127.0.0.1:8080/
curl http://127.0.0.1:8080/api/health
curl -i -X POST http://127.0.0.1:8080/api/quote \
  -H 'Content-Type: application/json' \
  -d '{"pickup":"Ameerpet","dropoff":"HiTech City","distance":5,"ride_type":"bike"}'
```

Expected: HTTP 200 for frontend and health, and a quote of INR 65 for the sample payload.

## 8. Access from outside the cluster

In AWS EC2 -> Security Groups -> Inbound rules, keep SSH 22 restricted to your IP, and add:

| Type | Protocol | Port | Source |
|---|---|---:|---|
| Custom TCP | TCP | 8080 | My IP (your public IPv4 /32) |

The EC2 instance must have a public reachable IPv4 address and an appropriate public subnet route/network ACL. In your own computer browser use:

```text
http://EC2_PUBLIC_IP:8080
```

Select a ride, generate a demo fare and confirm a booking. Do not enter real customer details. This HTTP lab does not provide authentication or TLS; keep the security group limited to your IP (or a trusted test CIDR). Do not open it to the entire Internet for production. A real public deployment needs HTTPS, authentication, rate limiting, data persistence, security hardening, operational monitoring and a production-grade cluster.

## 9. Test self-healing

```bash
kubectl --context kind-rapido-lab -n rapido get pods -l app=rapido-backend
kubectl --context kind-rapido-lab -n rapido delete pod REPLACE_WITH_ONE_BACKEND_POD_NAME
kubectl --context kind-rapido-lab -n rapido get pods -w
```

Press Ctrl+C to stop watching. Observe replacement Pod creation and check EndpointSlices again. This lab has only one kind node, so it does not provide node-level high availability.

## 10. Troubleshooting

| Symptom | What to check |
|---|---|
| ImagePullBackOff | Docker Hub username, repo visibility, v1 tags, network connectivity; describe the Pod |
| Service has no ready endpoints | Pod labels, selectors, readiness probe; get EndpointSlices |
| Ingress returns 404 | IngressClass, rules, controller logs, exact URL, web entrypoint |
| Ingress returns 503 | Backend Service endpoints and running Pods |
| Local curl fails | Traefik NodePort 30080, kind mapping 8080, controller readiness |
| Local curl works but public IP fails | EC2 public IP, inbound TCP 8080 source, public routing and network ACL |
| Browser loads UI but quote fails | /api/health and /api/quote through the same ingress |

```bash
kubectl --context kind-rapido-lab -n rapido describe pod POD_NAME
kubectl --context kind-rapido-lab -n rapido logs deployment/rapido-backend
kubectl --context kind-rapido-lab -n traefik logs deployment/traefik
docker ps
```

## 11. Cleanup

When finished, remove the test security group rule for port 8080. Check and then delete only the cluster created for this lab:

```bash
kind get clusters
kind delete cluster --name rapido-lab
```

The Docker Hub images remain published until you remove them from your repositories. Stop or terminate the EC2 instance if no longer needed; stopped instances can still incur storage and other attached-resource charges.

## Validation and references

The included tests exercise the API locally using Python's standard library:

```bash
python3 -m unittest discover -s tests -v
```

The project is a local training template; run the Docker builds, registry pushes, Helm install, Kubernetes deployment and EC2 exposure steps to verify them on your instance.

Official references:
- https://kubernetes.io/docs/tasks/tools/install-kubectl-linux/
- https://kind.sigs.k8s.io/docs/user/quick-start/
- https://kind.sigs.k8s.io/docs/user/configuration/#extra-port-mappings
- https://docs.helm.sh/docs/intro/install/
- https://doc.traefik.io/traefik/reference/routing-configuration/kubernetes/ingress/
- https://github.com/traefik/traefik-helm-chart
