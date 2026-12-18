#%%
import serial
import serial.tools.list_ports
import sys
import re
import keyboard
from datetime import datetime
import lakeshore

def open_comm(port='COM6', reply_timeout=0.25):
    """Opens an RS-232 connection to pump"""
    ports = serial.tools.list_ports.comports()
    for port_info in ports:
        print(f"Port: {port_info.device}, Description: {port_info.description}, HWID: {port_info.hwid}")

    # Guard against callers accidentally passing a Serial object instead of a COM string.
    if port is None:
        port = 'COM6'
    elif not isinstance(port, str):
        guessed_port = getattr(port, 'port', None)
        if isinstance(guessed_port, str) and guessed_port:
            port = guessed_port
        else:
            raise TypeError("open_comm(port=...) expects a COM port string, e.g. 'COM6'")

    # Open a serial port with a short reply timeout so the GUI does not appear hung
    try:
        timeout_value = float(reply_timeout)
    except Exception:
        timeout_value = 0.25
    if timeout_value <= 0:
        timeout_value = 0.25

    ser = serial.Serial(port, 9600, timeout=timeout_value, write_timeout=timeout_value)

    # Set pump into serial mode
    set_serial(ser)
    set_softstart_status(ser, True)
    reset_turbo_reading(ser)
    set_pressure_units(ser)

    return ser

def close_comm(ser):
    print("Closing serial connection.")
    ser.close()

def get_pressure_reading(ser):
    # Command: 02 80 32 32 34 (window: 224) 30 (read mode) 03 38 37 (CRC)
    print("Getting pressure reading...")
    cmd_str = "028032323430033837"
    cmd = bytes.fromhex(cmd_str)
    print(cmd)
    ser.write(cmd)
    data = ser.read(100)
    data = data[6:-6]
    pressure = data.decode('utf-8')
    return pressure

def get_pressure_units(ser):
    # Command: 02 80 31 36 33 (window: 163) 30 (read mode) 03 38 35 (CRC)
    print("Getting pressure units...")
    cmd_str = "02 80 31 36 33 30 03 38 37"
    ser.write(bytes.fromhex(cmd_str))
    data = ser.read(100)
    print(data)
    data = data[-4:-3].decode('utf-8')
    match data:
        case '0': return "mBar"
        case '1': return "Pascal"
        case '2': return "Torr"
        case _: return "Get units failed."

def set_pressure_units(ser):
    # Command: 02 80 31 36 33 (window: 163) 31 (write mode) 30 30 30 30 30 32 03 38 34 (CRC)
    print("Setting pressure units to torr...")
    cmd_str = "028031363331303030303032033834"
    ser.write(bytes.fromhex(cmd_str))
    data = ser.read(100)
    print(data)
    # Check if the response indicates success
    if data == b'\x02\x80\x15\x03\x38\x35':
        success = False
    else:
        success = True
    return success

def get_turbo_speed(ser):
    # Command: 02 80 32 32 36 30 03 38 35
    print("Getting turbo speed...")
    cmd_str = "028032323630033835"
    cmd = bytes.fromhex(cmd_str)
    print(cmd)
    ser.write(cmd)
    data = ser.read(100)
    print(data)
    data = data[6:-3]
    speed = data.decode('utf-8')
    speed = speed.lstrip('0') or '0'  # Remove leading zeros
    return speed

def reset_turbo_reading(ser):
    # Turn on turbo speed reading after pump stopped
    # Command: 02 80 31 36 37 31 31 03 
    print("Turning on turbo speed reading after pump stopped...")
    cmd_str = "02803136373131034233"
    cmd = bytes.fromhex(cmd_str)
    print(cmd)
    ser.write(cmd)
    data = ser.read(100)
    print(data)
    # Check if the response indicates success
    if data == b'\x02\x80\x15\x03\x38\x35':
        success = False
    else:
        success = True
    return success

def get_turbo_voltage(ser):
    # Command: 02 80 32 30 30 30 03 38 35
    print("Getting turbo voltage...")
    cmd_str =  "028032303130033830"
    cmd = bytes.fromhex(cmd_str)
    print(cmd)
    ser.write(cmd)
    data = ser.read(100)
    print(data)
    data = data[6:-3]
    voltage = data.decode('utf-8')
    voltage = voltage.lstrip('0') or '0'  # Remove leading zeros
    return voltage

def get_turbo_current(ser):
    # Command: 02 80 32 30 31 30 03 38 35
    print("Getting turbo current...")
    cmd_str = "028032303030033831"
    cmd = bytes.fromhex(cmd_str)
    print(cmd)
    ser.write(cmd)
    data = ser.read(100)
    print(data)
    data = data[6:-3]
    current = data.decode('utf-8')
    current = current.lstrip('0') or '0'  # Remove leading zeros
    return current

def get_turbo_power(ser):
    # Command: 02 80 32 30 32 30 03 38 33
    print("Getting turbo power...")
    cmd_str = "028032303230033833"
    cmd = bytes.fromhex(cmd_str)
    print(cmd)
    ser.write(cmd)
    data = ser.read(100)
    print(data)
    data = data[6:-3]
    power = data.decode('utf-8')
    power = power.lstrip('0') or '0'  # Remove leading zeros
    return power

def get_tipseal_life(ser):
    # Command: 02 80 33 35 38 30 03 38 43 (CRC = 0x8D)
    print("Getting tip seal life...")
    cmd_str = "028033353830033844"
    cmd = bytes.fromhex(cmd_str)
    print(cmd)
    ser.write(cmd)
    data = ser.read(100)
    print(data)
    data = data[6:-3]
    life = data.decode('utf-8')
    life = life.lstrip('0') or '0'  # Remove leading zeros
    return life

def reset_tipseal_life(ser):
    # Command: 02 80 33 35 38 31 30 30 30 30 30 30 03 38 44 (CRC = 0x8C)
    print("Resetting tip seal life...")
    cmd_str = "028033353831303030303030033844"
    cmd = bytes.fromhex(cmd_str)
    print(cmd)
    ser.write(cmd)
    data = ser.read(100)
    # Check if the response indicates success
    if data == b'\x02\x80\x15\x03\x38\x35':
        success = False
    else:
        success = True
    return success

def start_pump(ser):
    set_softstart_status(ser, True)
    # Command: 02 80 30 30 30 31 31 03 42 33
    print("Starting pump...")
    cmd_str = "02803030303131034233"
    cmd = bytes.fromhex(cmd_str)
    print(cmd)
    ser.write(cmd)
    data = ser.read(100)
    # Check if the response indicates success
    if data == b'\x02\x80\x06\x03\x38\x35':
        success = True
    else:
        success = False
    return success

def stop_pump(ser):
    # Command: 02 80 30 30 30 31 30 03 42 32
    print("Stopping pump...")
    cmd_str = "02803030303130034232"
    cmd = bytes.fromhex(cmd_str)
    print(cmd)
    ser.write(cmd)
    data = ser.read(100)
    print(data)
    # Check if the response indicates success
    if data == b'\x02\x80\x06\x03\x38\x35':
        success = True
    else:
        success = False

    # Turn on turbo speed reading after pump stopped
    # Command: 02 80 31 36 37 31 31 03 
    cmd_str = "02803136373131034233"
    cmd = bytes.fromhex(cmd_str)
    print(cmd)
    ser.write(cmd)
    data = ser.read(100)
    print(data)
    return success

def set_serial(ser):
    # Command: 02 80 30 30 38 31 30 03 42 41
    print("Setting serial mode...")
    cmd_str = "02803030383130034241"
    cmd = bytes.fromhex(cmd_str)
    print(cmd)
    ser.write(cmd)
    data = ser.read(100)
    print(data)
    # Check if the response indicates success
    if data == b'\x02\x80\x06\x03\x38\x35':
        success = True
    else:
        success = False
    return success

def set_softstart_status(ser, onoff):
    # Command: 02 80 31 30 30 31 31 03 42 32
    if onoff:
        print("Setting soft start on...")
        cmd_str = "02803130303131034232"
    else:
        print("Setting soft start off...")
        cmd_str = "02803130303130034233"
    cmd = bytes.fromhex(cmd_str)
    print(cmd)
    ser.write(cmd)
    data = ser.read(100)
    print(data)
    # Check if the response indicates success
    if data == b'\x02\x80\x06\x03\x38\x35':
        success = True
    else:
        success = False
    return success

def get_softstart_status(ser):
    # Command: 02 80 31 30 30 30 03 42 33
    print("Getting soft start status...")
    cmd_str = "028031303030033832"
    cmd = bytes.fromhex(cmd_str)
    print(cmd)
    ser.write(cmd)
    data = ser.read(100)
    print(data)
    # Check if the response indicates success
    if data == b'\x02\x80\x06\x03\x38\x35':
        success = True
    else:
        success = False
    return success

def get_pump_status(ser):
    # Command: 02 80 30 30 30 30 03 38 33
    print("Getting pump status...")
    cmd_str = "02803030303030034233"
    cmd = bytes.fromhex(cmd_str)
    print(cmd)
    ser.write(cmd)
    data = ser.read(100)
    print(data)
    # Check if the response indicates success
    if data[-4:-3] == b'1':
        status = "Running"
    elif data[-4:-3] == b'0':
        status = "Stopped"
    else:
        status = "Unknown"
    return status

def calculate_crc(hex_string: str) -> str:
    """Return the XOR CRC for a space-separated or contiguous hex string."""
    # Command should start with address, not include start bit, eg: 80 31 30 30 30 03
    if not isinstance(hex_string, str):
        raise TypeError("hex_string must be a string")

    # Convert the string to bytes; bytes.fromhex() accepts optional spaces.
    data = bytes.fromhex(hex_string)
    
    # Initialize result with 0 (XORing with 0 is a no-op)
    result = 0
    for byte in data:
        result ^= byte
        
    # Return result as a hex string (e.g., '0x1a')
    return hex(result)


# %% Test main
if __name__ == "__main__":
    ser = open_comm()
    print(get_turbo_speed(ser))
    print(get_turbo_voltage(ser))
    print(get_turbo_current(ser))
    print(get_turbo_power(ser))
    close_comm(ser)
