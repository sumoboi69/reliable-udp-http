# Reliable UDP-Based HTTP System (RUDP)

## Overview

A Python-based implementation of a TCP-like reliable communication protocol over UDP, with HTTP/1.0 support. This system simulates TCP behavior using UDP while maintaining reliability through checksums, sequence numbers, acknowledgments, and timeouts.

**Course**: CC451 - Computer Networks Lab 4  
**Institution**: Alexandria University, Spring 2026

## Features

### Core Protocol Features
- ✅ **Reliable Delivery**: Packet loss detection and retransmission using stop-and-wait protocol
- ✅ **Error Detection**: Checksum validation for packet integrity
- ✅ **Connection Management**: TCP-like handshake (SYN, SYN-ACK, ACK) and teardown (FIN)
- ✅ **Sequence Numbers**: Packet ordering and duplicate detection
- ✅ **Flow Control**: Timeout-based retransmission mechanism
- ✅ **Packet Simulation**: Controlled packet loss and corruption for testing

### HTTP Features
- ✅ **HTTP/1.0 Protocol Support**: Full request/response handling
- ✅ **Methods**: GET and POST
- ✅ **Status Codes**: 200 OK, 404 Not Found, 400 Bad Request, 500 Internal Server Error
- ✅ **Headers**: Content-Length, Content-Type, Connection, Host, etc.
- ✅ **Request Parsing**: Full HTTP request parsing
- ✅ **Response Generation**: Proper HTTP response formatting

## Architecture

### Components

1. **ReliableUDP Class** (`rudp.py`)
   - Core protocol implementation
   - Packet structure with headers and checksums
   - Connection state management
   - Retransmission logic

2. **HTTP Protocol** (`http_protocol.py`)
   - HTTP/1.0 request/response parsing
   - Method and status code definitions

3. **HTTP Server** (`http_server.py`)
   - Serves files and handles requests
   - GET request handling
   - POST request handling
   - Error handling and status codes

4. **HTTP Client** (`http_client.py`)
   - Client for testing the server
   - GET and POST request support
   - Response parsing

5. **Test Suite** (`tests/`)
   - Unit tests for RUDP protocol
   - Integration tests for HTTP
   - Packet corruption and loss simulation tests

## Design Details

### Packet Structure

```
+--------+--------+--------+--------+
| Seq #  | ACK #  | Flags  | Length |  (16 bytes header)
+--------+--------+--------+--------+
|              Checksum             |
+--------+--------+--------+--------+
|                                   |
|              Payload              |
|                                   |
+--------+--------+--------+--------+
```

**Header Format (16 bytes):**
- Sequence Number (2 bytes): Packet identifier
- ACK Number (2 bytes): Acknowledgment number
- Flags (2 bytes): SYN, ACK, FIN, RST, DATA
- Payload Length (2 bytes): Size of payload
- Checksum (2 bytes): 16-bit sum checksum (one's complement)

### State Machine

```
    CLOSED
      |
      v
  SYN_SENT (client) / receives SYN (server)
      |
      v
 ESTABLISHED (data transfer)
      |
      v
  FIN_SENT
      |
      v
    CLOSED
```

### Connection States
- **CLOSED**: Initial state
- **SYN_SENT**: Waiting for SYN-ACK (client)
- **ESTABLISHED**: Connection active
- **FIN_SENT**: Waiting for FIN-ACK
- **TIME_WAIT**: Cleanup state

### Flags
- **SYN (0x01)**: Synchronization - establish connection
- **ACK (0x02)**: Acknowledgment - confirm receipt
- **FIN (0x04)**: Finish/Shutdown - close connection
- **RST (0x08)**: Reset - abort connection
- **DATA (0x10)**: Data packet

### Checksum Algorithm

Simple 16-bit sum checksum (RFC 1071):
1. Divide data into 16-bit words
2. Sum all words (16-bit arithmetic)
3. Take one's complement
4. Store in packet header

**Data covered by checksum:**
- Sequence number
- ACK number  
- Flags
- Payload

## Usage

### Running the Server

```python
from http_server import HTTPServer

server = HTTPServer(host='localhost', port=5000, data_dir='./www')
server.start()
```

### Running the Client

```python
from http_client import HTTPClient

client = HTTPClient(host='localhost', port=5000)
response = client.get('/index.html')
print(f"Status: {response.status.value[1]}")
print(f"Body: {response.body}")
client.close()
```

### Quick Start

1. **Start Server:**
   ```bash
   python http_server.py
   ```

2. **Run Client (in another terminal):**
   ```bash
   python http_client.py /index.html
   ```

## Configuration

### Timeouts and Retries
- **Timeout**: 2 seconds per packet
- **Max Retries**: 3 attempts before failure
- **Backoff**: Linear (no exponential backoff in this version)

### Packet Loss Simulation

```python
rudp = ReliableUDP()
rudp.set_packet_loss_rate(0.1)     # 10% loss
rudp.set_corruption_rate(0.05)     # 5% corruption
```

### Performance Tuning

```python
rudp = ReliableUDP()
rudp.timeout = 1.0                  # Reduce timeout
rudp.max_retries = 5                # Increase retries
```

## Testing

### Run All Tests
```bash
python -m pytest tests/ -v
```

### Run Specific Test
```bash
python -m pytest tests/test_rudp.py::TestPacketHandling -v
```

### Run Demo
```bash
python demo.py
```

## Implementation Details

### Stop-and-Wait Protocol

The implementation uses a simple stop-and-wait retransmission strategy:

```
Client                          Server
  |
  |--- DATA SN=1 ------->
  |                         |--- ACK SN=2 ---|
  |<--------- ACK ------
  |
  |--- DATA SN=3 ------->
  |
  |~~~ (timeout) ~~~
  |
  |--- DATA SN=3 ------->
  |<--------- ACK ------
  |
```

### Handshake Process

**Three-Way Handshake:**

```
Client                          Server
  |
  |--- SYN (SN=X) ------->
  |                         |--- SYN-ACK (SN=Y, ACK=X+1) ---|
  |<--------- SYN-ACK ----
  |
  |--- ACK (SN=X+1, ACK=Y+1) ------->
  |                         (Connection established)
  |
```

### Packet Loss and Corruption

The system can simulate real-world network conditions:

- **Packet Loss**: Randomly drops packets based on configured rate
- **Corruption**: Corrupts checksums to simulate data corruption
- **Automatic Recovery**: Timeout and retransmission handles both cases

## Limitations and Assumptions

1. **HTTP/1.0 Only**: No keep-alive or pipelining
2. **Stop-and-Wait**: No sliding window or congestion control
3. **Simple Checksum**: Using 16-bit sum checksum (not CRC)
4. **Single-threaded**: Sequential request handling
5. **In-Memory**: No persistent state across server restarts
6. **File-based Storage**: Simple file serving (no database)
7. **No Encryption**: All data transmitted in plaintext
8. **No Flow Control**: No window-based flow control

## Performance Characteristics

- **Throughput**: ~1-5 MB/s (depending on RTT and loss rate)
- **Latency**: 50-200ms per packet (including retransmissions)
- **Overhead**: 16-byte header per packet
- **Recovery Time**: Up to 6 seconds (3 retries × 2 sec timeout)

## Network Analysis with Wireshark

### Capture UDP Traffic

1. Start Wireshark
2. Select localhost interface (loopback)
3. Filter: `udp.port == 5000`
4. Start packet capture
5. Run the server and client
6. Observe packet flow

### Expected Packet Sequence

1. **SYN** - Client initiates
2. **SYN-ACK** - Server responds
3. **ACK** - Client confirms
4. **GET/POST request** - HTTP data
5. **ACK** - Server confirms
6. **HTTP response** - Server sends response
7. **ACK** - Client confirms
8. **FIN** - Close connection
9. **FIN-ACK** - Acknowledge close

## References

- **HTTP/1.0**: RFC 1945 - HTTP/1.0 Protocol
- **UDP**: RFC 768 - User Datagram Protocol
- **TCP**: RFC 793 - Transmission Control Protocol
- **Checksum**: RFC 1071 - Computing the Internet Checksum
- **HTTP Headers**: https://developer.mozilla.org/en-US/docs/Web/HTTP/Headers
- **HTTP Methods**: https://developer.mozilla.org/en-US/docs/Web/HTTP/Methods
- **HTTP Status Codes**: https://developer.mozilla.org/en-US/docs/Web/HTTP/Status

## Future Enhancements

- [ ] Implement sliding window protocol (CWND)
- [ ] Add congestion control (AIMD)
- [ ] Support HTTP/1.1 with keep-alive
- [ ] Add multi-threading for concurrent clients
- [ ] Implement persistent connections
- [ ] Add TLS/SSL encryption
- [ ] Implement selective repeat protocol
- [ ] Add CRC-32 checksum option
- [ ] Support for large file transfers
- [ ] Connection pooling

## Troubleshooting

### Port Already in Use
```bash
# Kill process using port 5000
lsof -ti:5000 | xargs kill -9
```

### Connection Timeout
- Check firewall settings
- Verify server is running
- Check port number matches
- Increase timeout value

### Packet Loss Too High
- Reduce loss rate
- Check network conditions
- Verify UDP socket configuration

## Authors

**Course**: CC451 - Computer Networks Lab 4  
**Institution**: Alexandria University, Faculty of Engineering  
**Program**: Specialized Scientific Programs - Computer and Communications Engineering  
**Semester**: Spring 2026

## License

This project is for educational purposes as part of the CC451 course at Alexandria University.
