# TrueNAS Docker Monitor

Lightweight web dashboard for monitoring Docker containers on your NAS. Displays the name, image, status, published ports, and ID; includes counts, search, filters, and automatic refresh every 10 seconds. It does not provide actions to start, stop, or modify containers.

## Deploy on TrueNAS

Deploy from **Apps → Discover/Custom App** (or the Custom App option in your TrueNAS version); do not run Compose directly over SSH. This application's folder must be in a path that exists on the NAS. The examples below use:

`/mnt/<pool>/apps/truenas-docker-widget`

In the Custom App form, configure:

### General

- **Application Name:** `truenas-docker-widget`
- **Notes:** `Read-only Docker monitor for the LAN`

### Image Configuration

- **Repository:** `python`
- **Tag:** `3.13-alpine`
- **Pull Policy:** `If Not Present` (pulls the image if it is not already available locally)

### Container Configuration

- **Hostname:** leave blank (optional)
- **Entrypoint:** leave blank
- **Command:** add two separate items: `python` and `/app/server.py`. Do not enter them together as `python /app/server.py` in a single item; TrueNAS would try to run that entire string as the executable filename.
- **Time Zone:** `Europe/Madrid` (use your IANA time zone if different)
- **Environment Variables:** add:
  - `DOCKER_SOCKET` = `/var/run/docker.sock`
  - `PORT` = `8080`
- **Restart Policy:** `Unless Stopped`
- **Disable Builtin Healthcheck:** disabled
- **TTY**, **Stdin**, and **Devices:** disabled/empty

### Security Context Configuration

- **Privileged:** disabled
- **Capabilities:** do not add any
- **Custom User:** leave blank (image default user)

### Network Configuration

- **Host Network:** disabled
- **Ports:** add one TCP port:
  - Container Port: `8080`
  - Host Port: `8765`
  - Bind IP: NAS LAN address, if the form allows you to specify it
- **Networks** and **Custom DNS Setup:** leave at defaults/blank

### Storage Configuration

Add these five **Host Path** mounts, with **Read Only** enabled for all of them:

| Host Path (NAS) | Mount Path (container) |
| --- | --- |
| `/mnt/<pool>/apps/truenas-docker-widget/server.py` | `/app/server.py` |
| `/mnt/<pool>/apps/truenas-docker-widget/index.html` | `/app/index.html` |
| `/mnt/<pool>/apps/truenas-docker-widget/app.js` | `/app/app.js` |
| `/mnt/<pool>/apps/truenas-docker-widget/styles.css` | `/app/styles.css` |
| `/var/run/docker.sock` | `/var/run/docker.sock` |

The socket must exist on the host and be accessible to the container. If your installation stores it at a different path, use that path as the **Host Path** and update `DOCKER_SOCKET` with the corresponding path inside the container. Do not loosen the socket's global permissions to resolve an access error.

### Labels and resources

- **Labels:** none required
- **Enable Resource Limits:** optional; if enabled, `128 MiB` of memory is sufficient for the monitor
- **GPU Configuration:** not required

Save and deploy. Then open `http://<NAS-LAN-IP>:8765`. This is a standalone web dashboard; it is not installed inside the TrueNAS dashboard.

### Access from the TrueNAS Dashboard

TrueNAS 25.10 does not provide a supported mechanism for a third-party application to register its own dynamic widget in the Dashboard. Its **Custom** category is a static text card; application cards show status and resource usage and can link to the web portal, but they do not embed the application's interface.

To add a shortcut to the monitor from the Dashboard:

1. In **Portal Configuration**, add a portal with **Name** `Web UI`, **Protocol** `http`, **Use Node IP** enabled, **Port** `8765`, and **Path** `/`.
2. In **Dashboard → Configure → Add**, add a full-size card with **Card Category** `Apps`, **Card Type** `Application`, and select `truenas-docker-widget`. Save your changes.
3. Use the card's **Web UI** button to open the monitor in a new tab.

With this configuration, the Dashboard shows the application's status and resource usage and provides a shortcut to the monitor. Embedding the container table as a native card would require modifying and maintaining a custom build of the TrueNAS WebUI; this is not a feature installable through Custom App, and a system update could overwrite the modification.

### Troubleshooting

- If the log shows `exec: "python /app/server.py": stat python /app/server.py: no such file or directory` or `python: can't open file '// /app/server.py'`, edit the app and split the **Command** field into two exact items, with no leading or trailing spaces: `python` and `/app/server.py`. Leave **Entrypoint** blank and deploy again.
- If you then see an access error for `/var/run/docker.sock`, check that the socket exists on the NAS and that the Host Path mount points to it. Do not run the container as privileged or change the socket's global permissions.

If your version supports importing a Compose file, you can use `docker-compose.yml` as a starting point, replacing the relative file paths with the absolute NAS paths listed above. Compose publishes port `8765` by default.

## Security

- Restrict the dashboard port to your LAN or protect it with authentication on a reverse proxy. Do not expose it directly to the internet.
- The dashboard exposes only a fixed `GET` request to the Docker listing endpoint; it has no arbitrary-path proxy or operations to change container state.
- Mounting the socket as `:ro` does not make the Docker API read-only. Access to the Docker socket is, in practice, equivalent to host administrator privileges. Use this application only on a trusted NAS and keep the port private.
- If TrueNAS denies socket access due to permissions, do not broadly change the socket permissions. First check the method supported by your TrueNAS version for exposing the daemon to a custom application.

## Local testing

On a host with Docker Compose:

```sh
docker compose up -d
```

Check the status:

```sh
curl http://localhost:8765/healthz
curl http://localhost:8765/api/containers
```
