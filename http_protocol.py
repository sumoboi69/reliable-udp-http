from enum import Enum
from dataclasses import dataclass
from typing import Dict, Optional, List
import re

class HTTPMethod(Enum):
    GET = "GET"
    POST = "POST"
    HEAD = "HEAD"

class HTTPStatus(Enum):
    OK = (200, "OK")
    BAD_REQUEST = (400, "Bad Request")
    NOT_FOUND = (404, "Not Found")
    INTERNAL_ERROR = (500, "Internal Server Error")

@dataclass
class HTTPRequest:
    method: HTTPMethod
    path: str
    version: str = "HTTP/1.0"
    headers: Dict[str, str] = None
    body: bytes = b''
    
    def __post_init__(self):
        if self.headers is None:
            self.headers = {}
    
    def to_bytes(self) -> bytes:
        """Convert request to bytes"""
        lines = [f"{self.method.value} {self.path} {self.version}"]
        
        for key, value in self.headers.items():
            lines.append(f"{key}: {value}")
        
        lines.append("")  # Empty line before body
        
        request_str = "\r\n".join(lines)
        return request_str.encode() + b"\r\n" + self.body
    
    @staticmethod
    def from_bytes(data: bytes) -> 'HTTPRequest':
        """Parse HTTP request from bytes"""
        # Split headers and body
        try:
            header_end = data.find(b"\r\n\r\n")
            if header_end == -1:
                header_end = data.find(b"\n\n")
                headers_data = data[:header_end]
                body = data[header_end + 2:]
            else:
                headers_data = data[:header_end]
                body = data[header_end + 4:]
        except:
            raise ValueError("Invalid HTTP request")
        
        lines = headers_data.decode('utf-8', errors='ignore').split('\n')
        
        # Parse request line
        request_line = lines[0].strip().split()
        if len(request_line) < 2:
            raise ValueError("Invalid request line")
        
        method = HTTPMethod(request_line[0])
        path = request_line[1]
        version = request_line[2] if len(request_line) > 2 else "HTTP/1.0"
        
        # Parse headers
        headers = {}
        for line in lines[1:]:
            line = line.strip()
            if not line:
                break
            
            if ':' in line:
                key, value = line.split(':', 1)
                headers[key.strip()] = value.strip()
        
        return HTTPRequest(method, path, version, headers, body)

@dataclass
class HTTPResponse:
    status: HTTPStatus
    headers: Dict[str, str] = None
    body: bytes = b''
    
    def __post_init__(self):
        if self.headers is None:
            self.headers = {}
        
        # Set content length automatically
        if self.body:
            self.headers['Content-Length'] = str(len(self.body))
    
    def to_bytes(self) -> bytes:
        """Convert response to bytes"""
        status_code, status_text = self.status.value
        
        lines = [f"HTTP/1.0 {status_code} {status_text}"]
        
        for key, value in self.headers.items():
            lines.append(f"{key}: {value}")
        
        lines.append("")  # Empty line before body
        
        response_str = "\r\n".join(lines)
        return response_str.encode() + b"\r\n" + self.body
    
    @staticmethod
    def from_bytes(data: bytes) -> 'HTTPResponse':
        """Parse HTTP response from bytes"""
        try:
            header_end = data.find(b"\r\n\r\n")
            if header_end == -1:
                header_end = data.find(b"\n\n")
                headers_data = data[:header_end]
                body = data[header_end + 2:]
            else:
                headers_data = data[:header_end]
                body = data[header_end + 4:]
        except:
            raise ValueError("Invalid HTTP response")
        
        lines = headers_data.decode('utf-8', errors='ignore').split('\n')
        
        # Parse status line
        status_line = lines[0].strip().split()
        if len(status_line) < 2:
            raise ValueError("Invalid status line")
        
        status_code = int(status_line[1])
        
        # Find matching status
        status = HTTPStatus.OK
        for s in HTTPStatus:
            if s.value[0] == status_code:
                status = s
                break
        
        # Parse headers
        headers = {}
        for line in lines[1:]:
            line = line.strip()
            if not line:
                break
            
            if ':' in line:
                key, value = line.split(':', 1)
                headers[key.strip()] = value.strip()
        
        return HTTPResponse(status, headers, body)
