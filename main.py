from dotenv import load_dotenv
import os
from transports.telnet_transport import TelnetTransport
import logging
import sys
from drivers.remer_driver import RemerDriver

load_dotenv()


logging.basicConfig(
    level=logging.INFO,
    datefmt="%H:%M:%S",
    format="%(asctime)s | %(levelname)s | %(name)s | %(message)s",
    handlers=[
        logging.StreamHandler(sys.stdout)
    ]
)



password = os.getenv("PDU_PASSWORD")

if not password:
    raise RuntimeError('PDU_PASSWORD environment variable not set')





with TelnetTransport("10.1.91.52", 23, "admin", password) as client:

    driver = RemerDriver(client)


    number = 1

    print("Before:", driver.get_load(number))

    response = client.send_command(f"load {number} reboot")

    print("Raw response:", repr(response))
    print("After:", driver.get_load(number))






    #print("Before:", driver.get_load(number))
    #print("After:", driver.set_load_state(number, True))




    # version = driver.get_version()
    # status = driver.get_status()
    # load = driver.get_load(1)
    #
    # print(driver.get_version())
    # print(driver.get_status())
    # print(driver.get_loads())
    # print(driver.get_load(1))



    #client = TelnetTransport("10.1.91.52", 23, "admin", password)
    #client.send_command("version")







