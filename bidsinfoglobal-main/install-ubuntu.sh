#!/bin/bash

# Simple Ubuntu Package Installation Script for BidsInfoGlobal
# This script installs all required packages for the Docker project

set -e

echo "Installing packages for BidsInfoGlobal Docker project..."

# Update package list
sudo apt-get update -y

# Install essential packages
sudo apt-get install -y \
    curl \
    wget \
    git \
    unzip \
    software-properties-common \
    apt-transport-https \
    ca-certificates \
    gnupg \
    lsb-release \
    jq \
    cron \
    supervisor \
    inotify-tools \
    build-essential \
    python3-dev \
    python3-pip \
    python3-venv

# Install Docker
echo "Installing Docker..."
curl -fsSL https://download.docker.com/linux/ubuntu/gpg | sudo gpg --dearmor -o /usr/share/keyrings/docker-archive-keyring.gpg
echo "deb [arch=$(dpkg --print-architecture) signed-by=/usr/share/keyrings/docker-archive-keyring.gpg] https://download.docker.com/linux/ubuntu $(lsb_release -cs) stable" | sudo tee /etc/apt/sources.list.d/docker.list > /dev/null
sudo apt-get update -y
sudo apt-get install -y docker-ce docker-ce-cli containerd.io docker-buildx-plugin docker-compose-plugin

# Add user to docker group
sudo usermod -aG docker $USER

# Install Docker Compose (standalone)
echo "Installing Docker Compose..."
COMPOSE_VERSION=$(curl -s https://api.github.com/repos/docker/compose/releases/latest | jq -r .tag_name)
sudo curl -L "https://github.com/docker/compose/releases/download/${COMPOSE_VERSION}/docker-compose-$(uname -s)-$(uname -m)" -o /usr/local/bin/docker-compose
sudo chmod +x /usr/local/bin/docker-compose
sudo ln -sf /usr/local/bin/docker-compose /usr/bin/docker-compose

# Install Python 3.10+
echo "Installing Python 3.10..."
sudo add-apt-repository -y ppa:deadsnakes/ppa
sudo apt-get update -y
sudo apt-get install -y python3.10 python3.10-venv python3.10-dev python3-pip
sudo update-alternatives --install /usr/bin/python3 python3 /usr/bin/python3.10 1
sudo update-alternatives --install /usr/bin/python python /usr/bin/python3.10 1

# Install project-specific dependencies
echo "Installing project dependencies..."
sudo apt-get install -y \
    chromium-browser \
    chromium-chromedriver \
    libgl1-mesa-glx \
    libglib2.0-0 \
    libsm6 \
    libxext6 \
    libxrender-dev \
    libgomp1 \
    libgcc-s1 \
    libc6-dev

# Start and enable services
sudo systemctl start docker
sudo systemctl enable docker
sudo systemctl start cron
sudo systemctl enable cron
sudo systemctl start supervisor
sudo systemctl enable supervisor

echo "Installation completed!"
echo "Please log out and log back in for Docker group changes to take effect."
echo "Or run: newgrp docker"
