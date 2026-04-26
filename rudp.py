import socket
import struct
import time
import random
from enum import Enum
from dataclasses import dataclass
from typing import Optional, Tuple
import hashlib

# Protocol Flags
class Flags(Enum):
    SYN = 0x01
    ACK = 0x02
    FIN = 0x04
    RST = 0x08
    DATA = 0x10

# Connection States
class State(Enum):
    CLOSED = 0
    SYN_SENT = 1
    ESTABLISHED = 2
    FIN_SENT = 3
    TIME_WAIT = 4

@dataclass
class Header:
    """RUDP Packet Header (16 bytes fixed)"""
    seq_num: int
    ack_num: int
    flags: int
    payload_len: int
    checksum: int = 0
    
    HEADER_SIZE = 16
    FORMAT = '!HHHHH'  # Big-endian: 5 unsigned shorts (2 bytes each)
    
    def to_bytes(self) -> bytes:
        """Convert header to bytes"""
        return struct.pack(self.FORMAT,
                          self.seq_num & 0xFFFF,
                          self.ack_num & 0xFFFF,
                          self.flags & 0xFFFF,
                          self.payload_len & 0xFFFF,
                          self.checksum & 0xFFFF)
    
    @classmethod
    def from_bytes(cls, data: bytes) -> 'Header':
        """Create header from bytes"""
        if len(data) < cls.HEADER_SIZE:
            raise ValueError(f"Header too short: {len(data)} < {cls.HEADER_SIZE}")
        
        seq, ack, flags, length, checksum = struct.unpack(
            cls.FORMAT, data[:cls.HEADER_SIZE])
        return cls(seq, ack, flags, length, checksum)

@dataclass
class RUDPPacket:
    """RUDP Packet structure"""
    header: Header
    payload: bytes = b''
    
    def to_bytes(self) -> bytes:
        """Convert packet to bytes for transmission"""
        return self.header.to_bytes() + self.payload
    
    @classmethod
    def from_bytes(cls, data: bytes) -> 'RUDPPacket':
        """Create packet from bytes"""
        if len(data) < Header.HEADER_SIZE:
            raise ValueError("Incomplete packet")
        
        header = Header.from_bytes(data[:Header.HEADER_SIZE])
        payload = data[Header.HEADER_SIZE:]
        return cls(header, payload)
    
    def calculate_checksum(self) -> int:
        """
        Calculate checksum for the packet
        Includes: sequence number, ack number, flags, payload
        Using simple sum-based checksum
        """
        data = struct.pack('!HHH', self.header.seq_num, 
                          self.header.ack_num, self.header.flags)
        data += self.payload
        
        # Simple checksum: sum of all 16-bit words
        checksum = 0
        for i in range(0, len(data), 2):
            if i + 1 < len(data):
                word = (data[i] << 8) | data[i + 1]
            else:
                word = data[i] << 8
            checksum = (checksum + word) & 0xFFFF
        
        # One's complement
        checksum = (~checksum) & 0xFFFF
        return checksum if checksum != 0 else 0xFFFF
    
    def verify_checksum(self) -> bool:
        """Verify packet checksum"""
        stored_checksum = self.header.checksum
        calculated = self.calculate_checksum()
        return stored_checksum == calculated
    
    def set_checksum(self) -> None:
        """Calculate and set checksum in header"""
        self.header.checksum = self.calculate_checksum()

class ReliableUDP:
    """
    Reliable UDP Protocol Implementation
    Simulates TCP behavior over UDP with HTTP support
    """
    
    def __init__(self, host: str = 'localhost', port: int = 5000):
        self.host = host
        self.port = port
        self.socket = None
        self.state = State.CLOSED
        
        # Sequence numbers
        self.seq_num = random.randint(1000, 65535)
        self.ack_num = 0
        self.expected_seq = None
        
        # Connection info
        self.remote_addr = None
        
        # Timing
        self.timeout = 2.0  # 2 seconds
        self.max_retries = 3
        
        # Packet loss simulation
        self.packet_loss_rate = 0.0
        self.corruption_rate = 0.0
        self.drop_next_ack = False
        self.corrupt_next_checksum = False
        
        # Tracking
        self.packets_sent = 0
        self.packets_received = 0
        self.packets_dropped = 0
        self.packets_corrupted = 0
    
    def create_socket(self) -> None:
        """Create UDP socket"""
        self.socket = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
        self.socket.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
        self.socket.bind((self.host, self.port))
    
    def set_packet_loss_rate(self, rate: float) -> None:
        """Set simulated packet loss rate (0.0 to 1.0)"""
        self.packet_loss_rate = max(0.0, min(1.0, rate))
    
    def set_corruption_rate(self, rate: float) -> None:
        """Set simulated packet corruption rate (0.0 to 1.0)"""
        self.corruption_rate = max(0.0, min(1.0, rate))
    
    def should_drop_packet(self) -> bool:
        """Simulate packet loss"""
        if random.random() < self.packet_loss_rate:
            self.packets_dropped += 1
            return True
        return False
    
    def should_corrupt_packet(self) -> bool:
        """Simulate packet corruption"""
        if random.random() < self.corruption_rate:
            self.packets_corrupted += 1
            return True
        return False
    
    def _send_raw(self, packet: RUDPPacket, addr: Tuple[str, int], 
                  drop: bool = False, corrupt: bool = False) -> bool:
        """
        Send raw packet with optional loss/corruption simulation
        
        Args:
            packet: RUDPPacket to send
            addr: Destination address (host, port)
            drop: Simulate packet loss
            corrupt: Simulate checksum corruption
        
        Returns:
            True if packet was sent (not dropped), False if dropped
        """
        if drop or self.should_drop_packet():
            print(f"[LOSS] Dropped packet SN={packet.header.seq_num}")
            return False
        
        packet_data = packet.to_bytes()
        
        if corrupt or self.should_corrupt_packet():
            # Corrupt the checksum
            packet_data = bytearray(packet_data)
            packet_data[-2:] = bytes([0xFF, 0xFF])
            packet_data = bytes(packet_data)
            print(f"[CORRUPT] Corrupted checksum for SN={packet.header.seq_num}")
        
        self.socket.sendto(packet_data, addr)
        self.packets_sent += 1
        return True
    
    def _recv_with_timeout(self, timeout: float = None) -> Optional[Tuple[RUDPPacket, Tuple[str, int]]]:
        """
        Receive packet with timeout
        
        Returns:
            Tuple of (packet, address) or None if timeout
        """
        if timeout is None:
            timeout = self.timeout
        
        self.socket.settimeout(timeout)
        try:
            data, addr = self.socket.recvfrom(65535)
            self.packets_received += 1
            packet = RUDPPacket.from_bytes(data)
            return packet, addr
        except socket.timeout:
            return None
        except Exception as e:
            print(f"[ERROR] Socket error: {e}")
            return None
    
    def send_packet(self, payload: bytes, flags: int, 
                   addr: Tuple[str, int], retry: bool = True) -> bool:
        """
        Send packet with automatic retransmission
        
        Args:
            payload: Data to send
            flags: Packet flags
            addr: Destination address
            retry: Enable retransmission on timeout
        
        Returns:
            True if ACK received, False if failed after retries
        """
        for attempt in range(self.max_retries):
            # Create packet
            packet = RUDPPacket(
                Header(self.seq_num, self.ack_num, flags, len(payload)),
                payload
            )
            packet.set_checksum()
            
            # Send packet
            print(f"[SEND] SN={self.seq_num} ACK={self.ack_num} "
                  f"FLAGS={flags} LEN={len(payload)} (attempt {attempt + 1})")
            
            if not self._send_raw(packet, addr):
                continue  # Packet was dropped
            
            # Wait for ACK unless FIN or SYN without DATA
            if not retry or (flags & Flags.FIN.value):
                return True
            
            # Wait for acknowledgment
            result = self._recv_with_timeout()
            if result is None:
                print(f"[TIMEOUT] No ACK for SN={self.seq_num} (attempt {attempt + 1})")
                continue
            
            ack_packet, recv_addr = result
            
            # Validate checksum
            if not ack_packet.verify_checksum():
                print(f"[ERROR] Bad checksum for ACK packet")
                continue
            
            # Check if it's an ACK for our packet
            if ack_packet.header.flags & Flags.ACK.value:
                if ack_packet.header.ack_num == (self.seq_num + 1) & 0xFFFF:
                    print(f"[ACK] Received ACK={ack_packet.header.ack_num}")
                    self.seq_num = (self.seq_num + 1) & 0xFFFF
                    return True
        
        return False
    
    def receive_packet(self) -> Optional[Tuple[RUDPPacket, Tuple[str, int]]]:
        """
        Receive and validate packet
        
        Returns:
            Tuple of (packet, address) or None
        """
        result = self._recv_with_timeout()
        if result is None:
            return None
        
        packet, addr = result
        
        # Validate checksum
        if not packet.verify_checksum():
            print(f"[ERROR] Bad checksum, dropping packet from {addr}")
            return None
        
        print(f"[RECV] SN={packet.header.seq_num} ACK={packet.header.ack_num} "
              f"FLAGS={packet.header.flags} LEN={len(packet.payload)}")
        
        return packet, addr
    
    def send_ack(self, seq_num: int, addr: Tuple[str, int]) -> bool:
        """
        Send acknowledgment packet
        
        Args:
            seq_num: Sequence number to acknowledge
            addr: Destination address
        """
        ack_packet = RUDPPacket(
            Header((self.seq_num) & 0xFFFF, (seq_num + 1) & 0xFFFF, 
                   Flags.ACK.value, 0),
            b''
        )
        ack_packet.set_checksum()
        
        print(f"[SEND_ACK] SN={ack_packet.header.seq_num} "
              f"ACK={ack_packet.header.ack_num}")
        
        return self._send_raw(ack_packet, addr)
    
    def handshake_client(self, addr: Tuple[str, int]) -> bool:
        """
        Perform client-side handshake (SYN -> SYN-ACK -> ACK)
        
        Returns:
            True if handshake successful
        """
        self.remote_addr = addr
        self.state = State.SYN_SENT
        
        # Send SYN
        syn_packet = RUDPPacket(
            Header(self.seq_num, 0, Flags.SYN.value, 0),
            b''
        )
        syn_packet.set_checksum()
        
        print("[HANDSHAKE] Sending SYN")
        self._send_raw(syn_packet, addr)
        
        # Wait for SYN-ACK
        for attempt in range(self.max_retries):
            result = self._recv_with_timeout()
            if result is None:
                print(f"[TIMEOUT] No SYN-ACK (attempt {attempt + 1})")
                if attempt < self.max_retries - 1:
                    self._send_raw(syn_packet, addr)
                continue
            
            syn_ack_packet, recv_addr = result
            
            if not syn_ack_packet.verify_checksum():
                print("[ERROR] Bad SYN-ACK checksum")
                continue
            
            flags = syn_ack_packet.header.flags
            if flags & Flags.SYN.value and flags & Flags.ACK.value:
                print("[HANDSHAKE] Received SYN-ACK")
                self.expected_seq = syn_ack_packet.header.seq_num
                self.ack_num = syn_ack_packet.header.seq_num
                
                # Send ACK
                ack_packet = RUDPPacket(
                    Header(self.seq_num + 1, self.expected_seq + 1, 
                           Flags.ACK.value, 0),
                    b''
                )
                ack_packet.set_checksum()
                self._send_raw(ack_packet, addr)
                self.seq_num = (self.seq_num + 1) & 0xFFFF
                
                self.state = State.ESTABLISHED
                print("[HANDSHAKE] Connection established")
                return True
        
        return False
    
    def handshake_server(self, addr: Tuple[str, int]) -> bool:
        """
        Perform server-side handshake (receive SYN -> send SYN-ACK -> receive ACK)
        
        Args:
            addr: Client address
        
        Returns:
            True if handshake successful
        """
        self.remote_addr = addr
        self.state = State.ESTABLISHED
        
        # Handshake already received by caller
        # This method handles the response part
        
        # Send SYN-ACK
        syn_ack = RUDPPacket(
            Header(self.seq_num, self.ack_num, 
                   Flags.SYN.value | Flags.ACK.value, 0),
            b''
        )
        syn_ack.set_checksum()
        
        print("[HANDSHAKE] Sending SYN-ACK")
        self._send_raw(syn_ack, addr)
        
        # Wait for ACK
        result = self._recv_with_timeout(self.timeout)
        if result is None:
            print("[TIMEOUT] No ACK after SYN-ACK")
            return False
        
        ack_packet, _ = result
        
        if not ack_packet.verify_checksum():
            print("[ERROR] Bad ACK checksum")
            return False
        
        if ack_packet.header.flags & Flags.ACK.value:
            print("[HANDSHAKE] Received ACK, connection established")
            self.expected_seq = ack_packet.header.seq_num
            return True
        
        return False
    
    def close_connection(self, addr: Tuple[str, int]) -> None:
        """
        Close connection gracefully (send FIN)
        
        Args:
            addr: Remote address
        """
        if self.state == State.ESTABLISHED:
            self.state = State.FIN_SENT
            
            fin_packet = RUDPPacket(
                Header(self.seq_num, self.ack_num, Flags.FIN.value, 0),
                b''
            )
            fin_packet.set_checksum()
            
            print("[CLOSE] Sending FIN")
            self._send_raw(fin_packet, addr)
            
            # Wait for FIN-ACK
            result = self._recv_with_timeout(self.timeout)
            if result:
                fin_ack, _ = result
                if fin_ack.header.flags & Flags.ACK.value:
                    print("[CLOSE] Received FIN-ACK")
            
            self.state = State.CLOSED
    
    def get_stats(self) -> dict:
        """Get connection statistics"""
        return {
            'packets_sent': self.packets_sent,
            'packets_received': self.packets_received,
            'packets_dropped': self.packets_dropped,
            'packets_corrupted': self.packets_corrupted,
            'state': self.state.name
        }
