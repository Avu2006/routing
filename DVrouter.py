####################################################
# DVrouter.py
# Name: Nguyen Anh Vu
# HUID: 24020695
#####################################################

import json
from packet import Packet
from router import Router


class DVrouter(Router):
    """Distance vector routing protocol implementation."""

    def __init__(self, addr, heartbeat_time):
        Router.__init__(self, addr)  # Initialize base class - DO NOT REMOVE
        self.heartbeat_time = heartbeat_time
        self.last_time = 0
        self.INF = 16
        self.port_links = {}
        self.neighbor_dvs = {}
        self.dv = {self.addr: 0}
        self.ftable = {}

    def recompute(self):
        new_dv = {self.addr: 0}
        new_ftable = {}

        for port, (nb, cost) in self.port_links.items():
            if nb == self.addr:
                continue
            if cost < self.INF:
                if nb not in new_dv or cost < new_dv[nb]:
                    new_dv[nb] = cost
                    new_ftable[nb] = port

        for port, nb_dv in self.neighbor_dvs.items():
            if port not in self.port_links:
                continue
            _, link_cost = self.port_links[port]
            for dst, nb_cost in nb_dv.items():
                if dst == self.addr:
                    continue
                total = link_cost + nb_cost
                if total >= self.INF:
                    continue
                if dst not in new_dv or total < new_dv[dst]:
                    new_dv[dst] = total
                    new_ftable[dst] = port

        changed = (new_dv != self.dv) or (new_ftable != self.ftable)
        self.dv = new_dv
        self.ftable = new_ftable
        return changed

    def broadcast_dv(self):
        for port, (nb, _) in self.port_links.items():
            vec = {}
            for dst, cost in self.dv.items():
                out_port = self.ftable.get(dst)
                if (
                    out_port is not None
                    and out_port in self.port_links
                    and self.port_links[out_port][0] == nb
                ):
                    vec[dst] = self.INF
                else:
                    vec[dst] = cost
            pkt = Packet(Packet.ROUTING, self.addr, nb, json.dumps(vec))
            self.send(port, pkt)

    def handle_packet(self, port, packet):
        if packet.is_traceroute:
            out_port = self.ftable.get(packet.dst_addr)
            if out_port is not None:
                self.send(out_port, packet)
        else:
            if port not in self.port_links:
                return
            received_dv = json.loads(packet.content)
            if self.neighbor_dvs.get(port) != received_dv:
                self.neighbor_dvs[port] = received_dv
                if self.recompute():
                    self.broadcast_dv()

    def handle_new_link(self, port, endpoint, cost):
        old = self.port_links.get(port)
        if old is not None and old[0] != endpoint:
            self.neighbor_dvs.pop(port, None)
        self.port_links[port] = (endpoint, cost)
        self.recompute()
        self.broadcast_dv()

    def handle_remove_link(self, port):
        self.port_links.pop(port, None)
        self.neighbor_dvs.pop(port, None)
        self.recompute()
        self.broadcast_dv()

    def handle_time(self, time_ms):
        if time_ms - self.last_time >= self.heartbeat_time:
            self.last_time = time_ms
            self.broadcast_dv()

    def __repr__(self):
        return f"DVrouter(addr={self.addr}, dv={self.dv}, ftable={self.ftable})"
