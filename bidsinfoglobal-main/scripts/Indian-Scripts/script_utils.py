"""
Script Utilities for Standardized Indian Tender Scripts
Provides status tracking, timing, and standardized logging.
"""

import sys
import traceback
from datetime import datetime
from enum import Enum


class ScriptStatus(Enum):
    """Status enumeration for script execution"""
    SUCCESS = "✅ SUCCESS"
    FAILED = "❌ FAILED"
    PARTIAL = "⚠️ PARTIAL SUCCESS"
    ERROR = "🔴 ERROR"
    RUNNING = "🔄 RUNNING"


class ScriptExecutionTracker:
    """
    Tracks script execution metrics including timing, status, and records processed.
    Provides standardized logging format for all scripts.
    """
    
    def __init__(self, script_name, display_name=None):
        """
        Initialize the execution tracker.
        
        Args:
            script_name: Technical script name (e.g., "TD_StateCppp")
            display_name: Human-readable display name (defaults to script_name)
        """
        self.script_name = script_name
        self.display_name = display_name or script_name
        self.start_time = None
        self.end_time = None
        self.status = ScriptStatus.RUNNING
        self.records_scraped = 0
        self.error_message = None
        self.exception_traceback = None
        self.execution_order = None
        self.total_scripts = None
        
    def log_start(self, display_name=None, order=None, total=None):
        """
        Log the start of script execution with standardized format.
        
        Args:
            display_name: Override display name
            order: Execution order number
            total: Total number of scripts
        """
        if display_name:
            self.display_name = display_name
        self.execution_order = order
        self.total_scripts = total
        self.start_time = datetime.now()
        
        print("\n" + "=" * 78)
        print(" " * 28 + "SCRIPT START")
        print("=" * 78)
        print(f"Script Name:        {self.script_name}")
        print(f"Display Name:       {self.display_name}")
        print(f"Start Time:         {self._format_time(self.start_time)}")
        if order and total:
            print(f"Execution Order:    {order}/{total}")
        print(f"Status:             {ScriptStatus.RUNNING.value}")
        print("=" * 78 + "\n")
        
    def log_end(self, status, records_scraped=0, error_message=None, exception=None):
        """
        Log the end of script execution with summary.
        
        Args:
            status: ScriptStatus enum value
            records_scraped: Number of records successfully scraped
            error_message: Optional error message
            exception: Optional exception object
        """
        self.end_time = datetime.now()
        self.status = status
        self.records_scraped = records_scraped
        self.error_message = error_message
        
        if exception:
            self.exception_traceback = ''.join(traceback.format_exception(
                type(exception), exception, exception.__traceback__
            ))
        
    def log_exception(self, exception, records_scraped=0):
        """
        Log an exception that occurred during execution.
        
        Args:
            exception: The exception object
            records_scraped: Number of records scraped before failure
        """
        self.log_end(
            status=ScriptStatus.ERROR,
            records_scraped=records_scraped,
            error_message=str(exception),
            exception=exception
        )
        
    def print_summary(self):
        """Print execution summary at the end of script."""
        if not self.end_time:
            self.end_time = datetime.now()
            
        duration = self._calculate_duration()
        
        print("\n" + "=" * 78)
        print(" " * 29 + "SCRIPT END")
        print("=" * 78)
        print(f"Script Name:        {self.script_name}")
        print(f"Display Name:       {self.display_name}")
        print(f"Status:             {self.status.value}")
        print(f"Start Time:         {self._format_time(self.start_time)}")
        print(f"End Time:           {self._format_time(self.end_time)}")
        print(f"Duration:           {duration}")
        print(f"Records Scraped:    {self.records_scraped}")
        
        if self.error_message:
            print(f"\n{'─' * 78}")
            print("ERROR DETAILS:")
            print(f"{'─' * 78}")
            print(f"Error Message:      {self.error_message}")
            
        if self.exception_traceback:
            print(f"\nFull Traceback:")
            print(self.exception_traceback)
            
        print("=" * 78 + "\n")
        
    def _format_time(self, dt):
        """Format datetime with timezone."""
        if dt is None:
            return "N/A"
        return dt.strftime('%Y-%m-%d %H:%M:%S %Z') if dt else "N/A"
        
    def _calculate_duration(self):
        """Calculate and format duration."""
        if not self.start_time or not self.end_time:
            return "N/A"
            
        duration = self.end_time - self.start_time
        total_seconds = int(duration.total_seconds())
        
        hours = total_seconds // 3600
        minutes = (total_seconds % 3600) // 60
        seconds = total_seconds % 60
        
        parts = []
        if hours > 0:
            parts.append(f"{hours} hour{'s' if hours != 1 else ''}")
        if minutes > 0:
            parts.append(f"{minutes} minute{'s' if minutes != 1 else ''}")
        if seconds > 0 or not parts:
            parts.append(f"{seconds} second{'s' if seconds != 1 else ''}")
            
        return " ".join(parts)
        
    def get_status_dict(self):
        """
        Get execution status as a dictionary for logging/storage.
        
        Returns:
            dict: Status information
        """
        return {
            'script_name': self.script_name,
            'display_name': self.display_name,
            'status': self.status.name,
            'start_time': self._format_time(self.start_time),
            'end_time': self._format_time(self.end_time),
            'duration': self._calculate_duration(),
            'records_scraped': self.records_scraped,
            'error_message': self.error_message,
            'execution_order': self.execution_order,
        }


def setup_script_tracker(script_name, display_name=None, order=None, total=None):
    """
    Convenience function to set up and start a script tracker.
    
    Args:
        script_name: Technical script name
        display_name: Human-readable display name
        order: Execution order number
        total: Total number of scripts
        
    Returns:
        ScriptExecutionTracker: Initialized and started tracker
    """
    tracker = ScriptExecutionTracker(script_name, display_name)
    tracker.log_start(display_name, order, total)
    return tracker

