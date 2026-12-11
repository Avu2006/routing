####################################################
# LSrouter.py
# Name: Nguyen Anh Vu
# HUID: 24020695
#####################################################

import json
from packet import Packet
from router import Router


class LSrouter(Router):
    """Link state routing protocol implementation."""

    def __init__(self, addr, heartbeat_time):
        Router.__init__(self, addr)  # Initialize base class - DO NOT REMOVE
        self.heartbeat_time = heartbeat_time
        self.last_time = 0
        self.port_links = {}
        self.seq = 0
        self.lsdb = {self.addr: {}}
        self.seqs = {}
        self.ftable = {}

    def sync_own_links(self):
        links = {}
        for nb, cost in self.port_links.values():
            if nb not in links or cost < links[nb]:
                links[nb] = cost
        self.lsdb[self.addr] = links

    def rebuild_table(self):
        dist = {self.addr: 0}
        first_port = {}
        visited = {self.addr}

        for port, (nb, cost) in self.port_links.items():
            if nb == self.addr:
                continue
            if nb not in dist or cost < dist[nb]:
                dist[nb] = cost
                first_port[nb] = port

        while True:
            u = None
            best = float("inf")
            for node, d in dist.items():
                if node not in visited and d < best:
                    best = d
                    u = node
            if u is None:
                break
            visited.add(u)
            for v, w in self.lsdb.get(u, {}).items():
                if v in visited:
                    continue
                if v in self.lsdb and u not in self.lsdb[v]:
                    continue
                nd = best + w
                if nd < dist.get(v, float("inf")):
                    dist[v] = nd
                    first_port[v] = first_port[u]

        self.ftable = first_port

    def broadcast_own_lsa(self):
        data = {
            "origin": self.addr,
            "seq": self.seq,
            "links": self.lsdb[self.addr],
        }
        payload = json.dumps(data)
        for port, (nb, _) in self.port_links.items():
            pkt = Packet(Packet.ROUTING, self.addr, nb, payload)
            self.send(port, pkt)

    def handle_packet(self, port, packet):
        if packet.is_traceroute:
            out_port = self.ftable.get(packet.dst_addr)
            if out_port is not None:
                self.send(out_port, packet)
        else:
            if port not in self.port_links:
                return
            data = json.loads(packet.content)
            origin = data["origin"]
            seq = data["seq"]
            links = data["links"]

            if origin == self.addr:
                return
            if seq <= self.seqs.get(origin, -1):
                return

            self.seqs[origin] = seq
            if self.lsdb.get(origin) != links:
                self.lsdb[origin] = links
                self.rebuild_table()

            for p, (nb, _) in self.port_links.items():
                if p != port:
                    pkt = Packet(Packet.ROUTING, self.addr, nb, packet.content)
                    self.send(p, pkt)

    def handle_new_link(self, port, endpoint, cost):
        self.port_links[port] = (endpoint, cost)
        self.sync_own_links()
        self.seq += 1
        self.rebuild_table()
        self.broadcast_own_lsa()
        for origin, links in self.lsdb.items():
            if origin != self.addr and origin != endpoint:
                payload = json.dumps(
                    {
                        "origin": origin,
                        "seq": self.seqs[origin],
                        "links": links,
                    }
                )
                self.send(port, Packet(Packet.ROUTING, self.addr, endpoint, payload))

    def handle_remove_link(self, port):
        if port in self.port_links:
            del self.port_links[port]
            self.sync_own_links()
            self.seq += 1
            self.rebuild_table()
            self.broadcast_own_lsa()

    def handle_time(self, time_ms):
        if time_ms - self.last_time >= self.heartbeat_time:
            self.last_time = time_ms
            self.seq += 1
            self.broadcast_own_lsa()

    def __repr__(self):
        return f"LSrouter(addr={self.addr}, ftable={self.ftable})"
