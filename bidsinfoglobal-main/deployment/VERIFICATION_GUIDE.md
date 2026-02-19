# Deployment Verification Guide

## ✅ What You Need to Check

### 1. GitHub Secrets Verification

Go to your GitHub repository → **Settings** → **Secrets and variables** → **Actions** → **Repository secrets**

**Required Secrets:**
- ✅ `INDIA_SERVER_HOST` - Your India server IP
- ✅ `INDIA_SERVER_USERNAME` - `root`
- ✅ `INDIA_SERVER_PORT` - `22`
- ✅ `EUROPE_SERVER_HOST` - Your Europe server IP
- ✅ `EUROPE_SERVER_USERNAME` - `root`
- ✅ `EUROPE_SERVER_PORT` - `22`
- ✅ `SERVER_SSH_KEY` - Your private SSH key content

### 2. Server Preparation Verification

**On India Server:**
```bash
# SSH into India server
ssh root@YOUR_INDIA_SERVER_IP

# Check if project exists
ls -la /root/bidsinfoglobal-main/

# Check if deploy script is executable
ls -la /root/bidsinfoglobal-main/deployment/deploy.sh

# Test deploy script manually
cd /root/bidsinfoglobal-main
./deployment/deploy.sh
```

**On Europe Server:**
```bash
# SSH into Europe server
ssh root@YOUR_EUROPE_SERVER_IP

# Check if project exists
ls -la /root/bidsinfoglobal-main/

# Check if deploy script is executable
ls -la /root/bidsinfoglobal-main/deployment/deploy.sh

# Test deploy script manually
cd /root/bidsinfoglobal-main
./deployment/deploy.sh
```

### 3. SSH Key Verification

**Test SSH connection from your local machine:**
```bash
# Test India server
ssh -i ~/.ssh/github-actions-bidsinfoglobal root@YOUR_INDIA_SERVER_IP "echo 'India server connected'"

# Test Europe server
ssh -i ~/.ssh/github-actions-bidsinfoglobal root@YOUR_EUROPE_SERVER_IP "echo 'Europe server connected'"
```

## 🚀 How to Test Deployment Process

### Method 1: Push to India Branch (India Server)
```bash
# Switch to India branch
git checkout kvm-2-server-config

# Make a small change to any file
echo "# Test India deployment $(date)" >> README.md

# Commit and push to India branch
git add .
git commit -m "Test deployment to India server"
git push origin kvm-2-server-config
```

### Method 2: Push to Europe Branch (Europe Server)
```bash
# Switch to Europe branch
git checkout kvm-4-server-config

# Make a small change
echo "# Test Europe deployment $(date)" >> README.md

# Commit and push to Europe branch
git add .
git commit -m "Test deployment to Europe server"
git push origin kvm-4-server-config
```

### Method 3: Manual Trigger
1. Go to **Actions** tab in GitHub
2. Click **Multi-Server Deploy** workflow
3. Click **Run workflow**
4. Select branch (kvm-2-server-config for India, kvm-4-server-config for Europe)
5. Click **Run workflow**

## 📊 How to Monitor Deployment

### 1. GitHub Actions Logs
- Go to **Actions** tab in GitHub
- Click on the latest workflow run
- Check **Deploy to India Server** or **Deploy to Europe Server** step
- Look for success/failure messages

### 2. Server Logs
**On India Server:**
```bash
# Check Docker containers
docker-compose ps

# Check recent logs
docker-compose logs --tail=20

# Check cron jobs
docker exec script-runner crontab -l
```

**On Europe Server:**
```bash
# Check Docker containers
docker-compose ps

# Check recent logs
docker-compose logs --tail=20

# Check cron jobs
docker exec script-runner crontab -l
```

### 3. Service URLs
- **India Server Cron Monitor**: `http://YOUR_INDIA_SERVER_IP:8081`
- **India Server Logs API**: `http://YOUR_INDIA_SERVER_IP:8080`
- **Europe Server Cron Monitor**: `http://YOUR_EUROPE_SERVER_IP:8081`
- **Europe Server Logs API**: `http://YOUR_EUROPE_SERVER_IP:8080`

## 🔍 Troubleshooting

### Common Issues

1. **SSH Connection Failed**
   ```bash
   # Check if SSH key is correct
   ssh -i ~/.ssh/github-actions-bidsinfoglobal root@YOUR_SERVER_IP
   ```

2. **Deploy Script Not Found**
   ```bash
   # On server, check if script exists
   ls -la /root/bidsinfoglobal-main/deployment/deploy.sh
   chmod +x /root/bidsinfoglobal-main/deployment/deploy.sh
   ```

3. **Git Pull Failed**
   ```bash
   # On server, check git status
   cd /root/bidsinfoglobal-main
   git status
   git pull origin main
   ```

4. **Docker Issues**
   ```bash
   # On server, check Docker
   docker --version
   docker-compose --version
   docker-compose ps
   ```

## ✅ Success Indicators

**Deployment is successful when:**
- ✅ GitHub Actions shows green checkmark
- ✅ Docker containers are running (`docker-compose ps`)
- ✅ Cron jobs are scheduled (`docker exec script-runner crontab -l`)
- ✅ Services are accessible (Cron Monitor and Logs API)
- ✅ Latest code is pulled (`git log --oneline -1`)

## 🎯 Testing Checklist

- [ ] GitHub secrets are configured
- [ ] SSH keys are working
- [ ] Servers have the project cloned
- [ ] Deploy script is executable
- [ ] Manual deployment test passed
- [ ] Push to kvm-2-server-config branch triggers India deployment
- [ ] Push to kvm-4-server-config branch triggers Europe deployment
- [ ] Services are accessible after deployment
- [ ] Cron jobs are running
- [ ] Logs are being generated
