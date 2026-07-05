# Deployment Guide

This project supports multiple deployment methods depending on your requirements.

- Local Deployment (Windows)
- Docker Deployment
- Local Network Deployment
- Public Internet Deployment using Cloudflare Tunnel

---

# Option 1: Local Deployment (Windows)

## Step 1: Clone the Repository

```cmd
git clone https://github.com/gayas5/iac-project-dashboard.git
cd iac-project-dashboard
```

## Step 2: Install Dependencies

```cmd
pip install -r requirements.txt
```

## Step 3: Start the Server

```cmd
python server.py
```

Expected Output

```
DDMS listening on http://127.0.0.1:8765
```

## Step 4: Open the Website

```
http://localhost:8765
```

---

# Option 2: Local Network Deployment (Same Wi-Fi/LAN)

This allows other devices connected to the same network to access the application.

## Step 1: Configure the Server

Open **server.py**

Find

```python
HOST = "127.0.0.1"
PORT = 8765
```

Replace with

```python
HOST = "0.0.0.0"
PORT = 8765
```

Save the file.

---

## Step 2: Start the Server

```cmd
python server.py
```

---

## Step 3: Allow Windows Firewall

Run Command Prompt as Administrator.

```cmd
netsh advfirewall firewall add rule name="IAC Dashboard" dir=in action=allow protocol=TCP localport=8765
```

---

## Step 4: Find Your Local IP

```cmd
ipconfig
```

Example

```
IPv4 Address : 10.201.2.39
```

---

## Step 5: Open from Another Device

```
http://10.201.2.39:8765
```

---

# Option 3: Docker Deployment

## Step 1: Build Docker Image

```cmd
docker build -t iac-dashboard .
```

---

## Step 2: Verify Image

```cmd
docker images
```

---

## Step 3: Run Docker Container

```cmd
docker run -d ^
--name iac-dashboard ^
-p 8765:8765 ^
iac-dashboard
```

---

## Step 4: Verify Container

```cmd
docker ps
```

---

## Step 5: View Logs

```cmd
docker logs iac-dashboard
```

---

## Step 6: Access Application

```
http://localhost:8765
```

---

# Docker Management Commands

Start

```cmd
docker start iac-dashboard
```

Stop

```cmd
docker stop iac-dashboard
```

Restart

```cmd
docker restart iac-dashboard
```

Delete Container

```cmd
docker rm -f iac-dashboard
```

Delete Image

```cmd
docker rmi iac-dashboard
```

---

# Option 4: Public Deployment (Cloudflare Tunnel)

This method allows anyone on the Internet to access the application without AWS, Azure, GCP, or router port forwarding.

## Step 1: Download Cloudflared

Download the Windows executable from:

https://developers.cloudflare.com/cloudflare-one/connections/connect-networks/downloads/

Extract

```
cloudflared.exe
```

Move it to

```
C:\cloudflared
```

---

## Step 2: Start the Application

```cmd
cd "C:\Users\USER\Downloads\IAC Project Dashboard"

python server.py
```

Keep this terminal running.

---

## Step 3: Start Cloudflare Tunnel

Open another Command Prompt.

```cmd
cd C:\cloudflared
```

Run

```cmd
cloudflared tunnel --url http://localhost:8765
```

---

## Step 4: Cloudflare Generates a Public URL

Example

```
https://xxxxxxxx.trycloudflare.com
```

Anyone can access your website using this URL.

---

# Deployment Architecture

## Local Deployment

```
Browser
    │
    ▼
localhost:8765
    │
Python Server
```

---

## Local Network Deployment

```
Laptop
     │
Wi-Fi Router
     │
Other Devices
```

Access

```
http://<LOCAL_IP>:8765
```

Example

```
http://10.201.2.39:8765
```

---

## Docker Deployment

```
Browser
     │
localhost:8765
     │
Docker Container
     │
Python Server
```

---

## Public Deployment

```
Internet Users
        │
        ▼
Cloudflare Tunnel
        │
localhost:8765
        │
Python Server
```

---

# Useful Commands

Check Python

```cmd
python --version
```

Check Pip

```cmd
pip --version
```

Check Git

```cmd
git --version
```

Check Docker

```cmd
docker --version
```

Check Docker Engine

```cmd
docker info
```

Build Docker

```cmd
docker build -t iac-dashboard .
```

Run Docker

```cmd
docker run -d --name iac-dashboard -p 8765:8765 iac-dashboard
```

Running Containers

```cmd
docker ps
```

View Logs

```cmd
docker logs iac-dashboard
```

Find Local IP

```cmd
ipconfig
```

Check Listening Port

```cmd
netstat -ano | findstr 8765
```

Run Application

```cmd
python server.py
```

Start Tunnel

```cmd
cloudflared tunnel --url http://localhost:8765
```

---

# Troubleshooting

## `requirements.txt` not found

Move into the correct project directory.

```cmd
cd iac-project-dashboard
```

---

## Port Already in Use

```cmd
netstat -ano | findstr 8765
```

Stop the process.

```cmd
taskkill /PID <PID> /F
```

---

## Docker Not Running

Start Docker Desktop.

Verify

```cmd
docker info
```

---

## Cloudflare Tunnel Not Working

Verify:

- The Python server is running.
- Docker container (if used) is running.
- Cloudflared is running.
- The terminal running `cloudflared` remains open.

---

# Production Notes

- Keep the server or Docker container running continuously.
- For production use, consider a **named Cloudflare Tunnel** instead of a quick tunnel.
- Regularly update dependencies and Docker images.
- Back up the SQLite database (`data/` directory) before upgrades.
- Monitor application logs and system resources.
