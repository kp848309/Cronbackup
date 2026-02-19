"""
Proxy Management Module for BidsInfoGlobal

This module provides proxy management functionality including:
- Proxy configuration and rotation
- Proxy testing and validation
- Automatic proxy switching
- Proxy statistics and monitoring

AUTHOR: BidsInfoGlobal
VERSION: 1.0
"""

import time
import logging
from typing import List, Dict, Optional, Tuple
from selenium.webdriver.chrome.options import Options
from selenium.webdriver.common.by import By
from selenium.webdriver.support.ui import WebDriverWait
from selenium.webdriver.support import expected_conditions as EC

from bidsinfoglobal import functions as fn, logs


class ProxyManager:
    """
    Manages proxy configuration, rotation, and testing for web scraping operations.
    """
    
    def __init__(self, 
                 proxies: List[Dict[str, str]], 
                 enable_rotation: bool = True, 
                 rotation_interval: int = 5,
                 test_proxies: bool = True):
        """
        Initialize the proxy manager.
        
        Args:
            proxies (List[Dict[str, str]]): List of proxy configurations
                Each proxy should have: {"host", "port", "username", "password"}
            enable_rotation (bool): Whether to enable automatic proxy rotation
            rotation_interval (int): Rotate proxy every N requests
            test_proxies (bool): Whether to test proxies before using them
        """
        self.proxies = proxies
        self.enable_rotation = enable_rotation
        self.rotation_interval = rotation_interval
        self.test_proxies = test_proxies
        
        # Initialize state
        self.current_proxy_index = 0
        self.request_count = 0
        self.working_proxies = []
        self.failed_proxies = []
        
        # Setup logging
        self.logger = logs.Logging("PROXY_MANAGER")
        
        # Test proxies if requested
        if self.test_proxies and self.proxies:
            self.test_all_proxies()
    
    def get_current_proxy(self) -> Optional[Dict[str, str]]:
        """Get the current proxy configuration."""
        if not self.proxies:
            return None
        return self.proxies[self.current_proxy_index]
    
    def format_proxy_string(self, proxy: Dict[str, str]) -> str:
        """Format proxy string for Chrome options."""
        if not proxy:
            return ""
        
        if proxy.get('username') and proxy.get('password'):
            return f"{proxy['username']}:{proxy['password']}@{proxy['host']}:{proxy['port']}"
        else:
            return f"{proxy['host']}:{proxy['port']}"
    
    def rotate_proxy(self) -> bool:
        """Rotate to the next proxy in the list."""
        if not self.proxies or not self.enable_rotation:
            return False
        
        self.current_proxy_index = (self.current_proxy_index + 1) % len(self.proxies)
        new_proxy = self.proxies[self.current_proxy_index]
        
        self.logger.log(
            message=f"Rotating to proxy {self.current_proxy_index + 1}: {new_proxy['host']}:{new_proxy['port']}", 
            category='INFO'
        )
        return True
    
    def should_rotate_proxy(self) -> bool:
        """Check if it's time to rotate the proxy."""
        if not self.enable_rotation:
            return False
        
        self.request_count += 1
        return self.request_count % self.rotation_interval == 0
    
    def add_proxy_options(self, options: List[str]) -> List[str]:
        """Add proxy configuration to Chrome options."""
        if not self.proxies:
            return options
        
        current_proxy = self.get_current_proxy()
        if current_proxy:
            proxy_string = self.format_proxy_string(current_proxy)
            options.append(f'--proxy-server={proxy_string}')
            
            self.logger.log(
                message=f"Proxy configured: {current_proxy['host']}:{current_proxy['port']}", 
                category='INFO'
            )
            self.logger.log(
                message=f"Using proxy {self.current_proxy_index + 1} of {len(self.proxies)}", 
                category='INFO'
            )
        
        return options
    
    def test_proxy_connectivity(self, driver) -> bool:
        """Test proxy connectivity by loading a simple page."""
        try:
            self.logger.log(message="Testing proxy connectivity...", category='INFO')
            
            # Test with a simple, fast website
            test_url = "http://httpbin.org/ip"
            driver.get(test_url)
            
            # Wait for page to load
            WebDriverWait(driver, timeout=20).until(
                lambda d: d.execute_script("return document.readyState") == "complete"
            )
            
            # Check if we can see the IP information
            page_source = driver.page_source
            if "origin" in page_source.lower() or "ip" in page_source.lower():
                self.logger.log(message="Proxy connectivity test successful", category='INFO')
                
                # Get the IP address shown (should be proxy IP)
                try:
                    import re
                    ip_match = re.search(r'"origin":\s*"([^"]+)"', page_source)
                    if ip_match:
                        proxy_ip = ip_match.group(1)
                        self.logger.log(message=f"Connected through IP: {proxy_ip}", category='INFO')
                except:
                    pass
                
                return True
            else:
                self.logger.log(message="Proxy connectivity test failed - page content unexpected", category='WARNING')
                return False
                
        except Exception as e:
            self.logger.log(
                message="Proxy connectivity test failed",
                category='WARNING', 
                exception=e
            )
            return False
    
    def test_all_proxies(self) -> List[Dict[str, str]]:
        """Test all proxies to find working ones."""
        if not self.proxies:
            self.logger.log(message="No proxies configured", category='INFO')
            return []
        
        self.working_proxies = []
        self.failed_proxies = []
        
        self.logger.log(message="Testing all proxies...", category='INFO')
        
        for i, proxy in enumerate(self.proxies):
            try:
                self.logger.log(message=f"Testing proxy {i+1}: {proxy['host']}:{proxy['port']}", category='INFO')
                
                # Create temporary driver with this proxy
                options = [
                    '--headless',
                    '--disable-gpu',
                    '--no-sandbox',
                    '--disable-dev-shm-usage'
                ]
                
                proxy_string = self.format_proxy_string(proxy)
                options.append(f'--proxy-server={proxy_string}')
                
                temp_driver = fn.init_chrome_driver(options_list=options)
                temp_driver.set_page_load_timeout(30)
                
                # Test with a simple website
                temp_driver.get("http://httpbin.org/ip")
                time.sleep(5)
                
                page_source = temp_driver.page_source
                if "origin" in page_source.lower():
                    self.working_proxies.append(proxy)
                    self.logger.log(message=f"Proxy {i+1} is working", category='INFO')
                else:
                    self.failed_proxies.append(proxy)
                    self.logger.log(message=f"Proxy {i+1} failed", category='WARNING')
                
                temp_driver.quit()
                
            except Exception as e:
                self.failed_proxies.append(proxy)
                self.logger.log(message=f"Proxy {i+1} test failed: {str(e)}", category='ERROR')
                continue  # Continue testing other proxies even if one fails
        
        # Update working proxies list
        if self.working_proxies:
            self.proxies = self.working_proxies
            self.current_proxy_index = 0
            self.logger.log(
                message=f"Proxy test completed. {len(self.working_proxies)} out of {len(self.proxies)} proxies are working", 
                category='INFO'
            )
        else:
            self.logger.log(message="No working proxies found!", category='WARNING')
        
        return self.working_proxies
    
    def get_proxy_statistics(self) -> Dict:
        """Get current proxy usage statistics."""
        if not self.proxies:
            return {"status": "No proxies configured"}
        
        stats = {
            "total_proxies": len(self.proxies),
            "working_proxies": len(self.working_proxies) if self.working_proxies else len(self.proxies),
            "failed_proxies": len(self.failed_proxies),
            "current_proxy_index": self.current_proxy_index,
            "current_proxy": self.proxies[self.current_proxy_index] if self.proxies else None,
            "requests_made": self.request_count,
            "rotation_interval": self.rotation_interval,
            "next_rotation_at": (self.request_count // self.rotation_interval + 1) * self.rotation_interval if self.enable_rotation else "Disabled",
            "rotation_enabled": self.enable_rotation
        }
        
        return stats
    
    def display_proxy_info(self):
        """Display current proxy information."""
        if not self.proxies:
            self.logger.log(message="No proxies configured", category='INFO')
            return
        
        stats = self.get_proxy_statistics()
        self.logger.log(message=f"Proxy Statistics: {stats}", category='INFO')
        
        # Display all available proxies
        self.logger.log(message="Available proxies:", category='INFO')
        for i, proxy in enumerate(self.proxies):
            status = "ACTIVE" if i == self.current_proxy_index else "INACTIVE"
            self.logger.log(
                message=f"  Proxy {i+1}: {proxy['host']}:{proxy['port']} - {status}", 
                category='INFO'
            )
    
    def reset_rotation_counter(self):
        """Reset the rotation counter."""
        self.request_count = 0
        self.logger.log(message="Proxy rotation counter reset", category='DEBUG')
    
    def set_rotation_interval(self, interval: int):
        """Set a new rotation interval."""
        self.rotation_interval = interval
        self.logger.log(message=f"Proxy rotation interval set to {interval}", category='INFO')
    
    def enable_proxy_rotation(self, enable: bool = True):
        """Enable or disable proxy rotation."""
        self.enable_rotation = enable
        status = "enabled" if enable else "disabled"
        self.logger.log(message=f"Proxy rotation {status}", category='INFO')
    
    def add_proxy(self, proxy: Dict[str, str]):
        """Add a new proxy to the list."""
        self.proxies.append(proxy)
        self.logger.log(
            message=f"Added new proxy: {proxy['host']}:{proxy['port']}", 
            category='INFO'
        )
    
    def remove_proxy(self, proxy: Dict[str, str]):
        """Remove a proxy from the list."""
        if proxy in self.proxies:
            self.proxies.remove(proxy)
            self.logger.log(
                message=f"Removed proxy: {proxy['host']}:{proxy['port']}", 
                category='INFO'
            )
    
    def get_working_proxies(self) -> List[Dict[str, str]]:
        """Get list of working proxies."""
        return self.working_proxies if self.working_proxies else self.proxies
    
    def get_failed_proxies(self) -> List[Dict[str, str]]:
        """Get list of failed proxies."""
        return self.failed_proxies


# Factory function for creating proxy managers with common configurations
def create_webshare_proxy_manager(proxies: List[Dict[str, str]] = None, 
                                rotation_interval: int = 5,
                                test_proxies: bool = True) -> ProxyManager:
    """
    Create a proxy manager configured for Webshare proxies.
    
    Args:
        proxies: List of Webshare proxy configurations (if None, uses default list)
        rotation_interval: How often to rotate proxies
        test_proxies: Whether to test proxies before use
    
    Returns:
        ProxyManager instance configured for Webshare proxies
    """
    if proxies is None:
        # Default Webshare proxy list - update these with your actual credentials
        proxies = [
            {"host": "23.95.150.145", "port": "6114", "username": "hsdsrmeg", "password": "oq9fsu41aw5l"},
            {"host": "198.23.239.134", "port": "6540", "username": "hsdsrmeg", "password": "oq9fsu41aw5l"},
            {"host": "45.38.107.97", "port": "6014", "username": "hsdsrmeg", "password": "oq9fsu41aw5l"},
            {"host": "207.244.217.165", "port": "6712", "username": "hsdsrmeg", "password": "oq9fsu41aw5l"},
            {"host": "107.172.163.27", "port": "6543", "username": "hsdsrmeg", "password": "oq9fsu41aw5l"},
            {"host": "104.222.161.211", "port": "6343", "username": "hsdsrmeg", "password": "oq9fsu41aw5l"},
            {"host": "64.137.96.74", "port": "6641", "username": "hsdsrmeg", "password": "oq9fsu41aw5l"},
            {"host": "216.10.27.159", "port": "6837", "username": "hsdsrmeg", "password": "oq9fsu41aw5l"},
            {"host": "136.0.207.84", "port": "6661", "username": "hsdsrmeg", "password": "oq9fsu41aw5l"},
            {"host": "142.147.128.93", "port": "6593", "username": "hsdsrmeg", "password": "oq9fsu41aw5l"},
        ]
    
    return ProxyManager(
        proxies=proxies,
        enable_rotation=True,
        rotation_interval=rotation_interval,
        test_proxies=test_proxies
    )


def create_rotating_proxy_manager(proxies: List[Dict[str, str]], 
                                rotation_interval: int = 10,
                                test_proxies: bool = False) -> ProxyManager:
    """
    Create a proxy manager with rotation enabled.
    
    Args:
        proxies: List of proxy configurations
        rotation_interval: How often to rotate proxies
        test_proxies: Whether to test proxies before use
    
    Returns:
        ProxyManager instance with rotation enabled
    """
    return ProxyManager(
        proxies=proxies,
        enable_rotation=True,
        rotation_interval=rotation_interval,
        test_proxies=test_proxies
    )


def create_static_proxy_manager(proxies: List[Dict[str, str]], 
                              test_proxies: bool = True) -> ProxyManager:
    """
    Create a proxy manager without rotation (static proxy).
    
    Args:
        proxies: List of proxy configurations (only first one will be used)
        test_proxies: Whether to test proxies before use
    
    Returns:
        ProxyManager instance without rotation
    """
    return ProxyManager(
        proxies=proxies,
        enable_rotation=False,
        rotation_interval=0,
        test_proxies=test_proxies
    )
