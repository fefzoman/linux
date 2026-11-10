# Lesson 10 — Linux Networking: from packets to working applications

> **Level:** Linux fundamentals → practical systems engineering  
> **Prerequisites:** processes, file descriptors, directory tree, permissions, and basic shell commands  
> **Outcome:** explain how Linux moves data between processes and diagnose *where* a failed connection breaks.

This lesson extends the original **Networking** and **Practice: inspect networking** notes. It keeps their safe inspection exercises, but explains the architecture beneath the commands. Examples use Linux with `iproute2` (`ip`, `ss`), GNU tools, and optionally `curl`, `dig`, `nmcli`, and Python 3. Command output varies by distribution, host, VM, WSL, and container.

**Safety:** Unless explicitly labeled optional/administrative, the exercises are read-only. The only local server is started by you on loopback and stopped afterward. Do not run network-reconfiguration commands on a remote machine you depend on for SSH access.

## Learning map

1. [The mental model: one HTTP request](#1-the-mental-model-one-http-request)
2. [Interfaces and the link layer](#2-interfaces-and-the-link-layer)
3. [Encapsulation, frames, packets, and MTU](#3-encapsulation-frames-packets-and-mtu)
4. [IP addresses, subnetting, and IPv6](#4-ip-addresses-subnetting-and-ipv6)
5. [Routing, gateways, and neighbor discovery](#5-routing-gateways-and-neighbor-discovery)
6. [DHCP, DNS, and name resolution](#6-dhcp-dns-and-name-resolution)
7. [TCP, UDP, ports, and the connection lifecycle](#7-tcp-udp-ports-and-the-connection-lifecycle)
8. [Linux sockets and service accessibility](#8-linux-sockets-and-service-accessibility)
9. [Firewalls, NAT, and network namespaces](#9-firewalls-nat-and-network-namespaces)
10. [Practical troubleshooting](#10-practical-troubleshooting)
11. [Hands-on labs](#11-hands-on-labs)
12. [Command reference](#12-command-reference)
13. [Knowledge check and answers](#13-knowledge-check-and-answers)
14. [Glossary and references](#14-glossary-and-references)

---

## 1. The mental model: one HTTP request

**Networking is communication between endpoints.** In Linux, applications use sockets, the kernel implements networking protocols, and network interfaces transmit data to another host or deliver it locally. A website is not contacted by one magical operation; several independent systems cooperate.

<img src="images/1001-network_stack.png" alt="Network stack from a user process to a remote service" width="675">

### 1.1 Protocol layers: what each solves

| Layer / concern | Question it answers | Examples |
|---|---|---|
| Application | What does the data *mean*? | HTTP, SSH, DNS |
| Security/session (often inside the application stack) | Is communication encrypted and authenticated? | TLS for HTTPS |
| Transport | Which process endpoint? What delivery semantics? | TCP, UDP, ports |
| Network | Which host/network and next router? | IPv4, IPv6, ICMP |
| Link | How does the next local hop receive a frame? | Ethernet, Wi-Fi, MAC, ARP/ND |
| Physical | How do actual bits move? | Copper, fiber, radio |

The OSI seven-layer model is useful vocabulary, but Linux/IP engineering commonly uses the **TCP/IP stack**. Do not assume every technology maps cleanly to a single OSI layer.

### 1.2 Following `curl https://example.com`

Assuming no proxy and no reusable connection, a typical request proceeds as follows:

1. **Name lookup:** the application resolves `example.com` to an A/AAAA address, possibly using cache, `/etc/hosts`, or DNS.
2. **Route selection:** the kernel picks a route, outgoing interface, source address, and possibly a next-hop gateway.
3. **Link delivery:** for a local Ethernet/Wi-Fi next hop, the system discovers the neighbor's link-layer address if necessary.
4. **Transport connection:** a TCP client chooses a source port and establishes a connection to destination port `443`.
5. **TLS:** the client negotiates encryption and validates the certificate and intended hostname.
6. **HTTP:** the client sends an HTTP request and receives response headers/body over the protected connection.
7. **Cleanup/reuse:** connections can be retained for additional requests or closed.

This is a *conceptual* sequence. Modern applications can reuse DNS answers, run steps concurrently, select IPv6/IPv4 dynamically, use proxies, and use **HTTP/3 over QUIC/UDP**, rather than TCP. DNS itself is not necessarily queried for every request.

**Useful distinction:** `ping example.com` tests ICMP reachability (plus name lookup). It does **not** validate TCP/443, TLS, or HTTP.

---

## 2. Interfaces and the link layer

A Linux **network interface** is a kernel-managed attachment point to a network. An interface can be physical (`enp3s0`, `wlan0`), virtual (`veth...`, `tun0`), a bridge (`br0`), a VLAN (`eth0.100`), or loopback (`lo`). Names depend on platform and configuration.

<img src="images/1002-interfaces.png" alt="Physical, virtual, bridge, and loopback interfaces" width="675">

### 2.1 Observe interfaces without changing them

```bash
ip -brief link             # names, administrative and link states
ip -brief address          # address + CIDR prefix on each interface
ip -d link show            # more interface metadata; can be verbose
ip -s link show            # packet/error/drop counters
ls -l /sys/class/net       # kernel-exposed interface entries
```

Example output (illustrative):

```text
$ ip -brief address
lo               UNKNOWN  127.0.0.1/8 ::1/128
eth0             UP       192.168.10.20/24 fe80::1a2b/64
```

**`UP` is not equivalent to internet connectivity.** Distinguish:

- **Administrative state:** whether interface operation is enabled (`UP`/`DOWN`).
- **Carrier/operational state:** whether the link is actually usable (especially on physical Ethernet).
- **Layer-3 configuration:** whether an appropriate IP address exists.
- **End-to-end reachability:** whether routing, filtering, and remote service all work.

An interface can have **zero, one, or multiple** addresses. `lo` is virtual, and its `UNKNOWN` operational state is not inherently a problem.

### 2.2 MAC versus IP address

A **MAC address** is typically a link-layer identifier used on local Ethernet-like networks. An **IP address** is a network-layer address used for routing between networks. MAC addresses are not meaningful as global internet destinations; they change at router hops, whereas source/destination IP addresses normally remain end-to-end (except NAT or tunneling scenarios).

- **Switch:** forwards Ethernet frames within a local layer-2 network using learned MAC addresses.
- **Router:** forwards IP packets between networks using routes; rebuilds the outgoing link-layer framing.
- **Gateway:** the next router a host uses for certain routes, often the default route.
- **Loopback:** `127.0.0.1` (IPv4) or `::1` (IPv6) refers to the current network namespace/host, not another machine.

A service listening on `127.0.0.1` is only accessible from the same network namespace, except through an intentional forwarding/proxy mechanism.

### 2.3 Link-local and neighbor discovery

On IPv4 Ethernet, **ARP** resolves the next-hop IPv4 address to a MAC address. On IPv6, **Neighbor Discovery (ND)** uses ICMPv6. The kernel maintains a **neighbor table**:

```bash
ip neigh show
ip -6 neigh show
```

Entries may be `REACHABLE`, `STALE`, `DELAY`, `FAILED`, etc. A `STALE` entry is not automatically a fault: it means recent reachability has not been confirmed.

---

## 3. Encapsulation, frames, packets, and MTU

When you send application bytes, each protocol adds information required by its layer.

<img src="images/1003-encapsulation.png" alt="Encapsulation from HTTP data to an Ethernet frame" width="675">

For a *typical* HTTPS over TCP/IPv4 transfer on Ethernet:

```text
Application HTTP bytes
    ↓ encrypted into TLS records
TCP segment: [TCP header | application/TLS bytes]
    ↓
IPv4 packet: [IP header | TCP segment]
    ↓
Ethernet frame: [Ethernet header | IPv4 packet | frame trailer]
```

On receipt, the inverse operation (**decapsulation**) delivers bytes to the appropriate socket/process. This is why an application works with a TCP **byte stream** instead of parsing raw Ethernet frames.

### 3.1 MTU, MSS, and fragmentation

- **MTU (maximum transmission unit):** maximum IP packet size carried in a link-layer payload on a given path/interface; common Ethernet MTU is `1500` bytes.
- **MSS (maximum segment size):** TCP payload size suggested for a path, accounting for IP and TCP headers.
- For **1500-byte MTU**, basic IPv4 (20-byte header) + TCP (20-byte header) gives **1460-byte TCP payload**, *before optional headers/extensions*. IPv6 with a basic 40-byte header gives **1440 bytes**, again before extensions.
- **Path MTU discovery** tries to avoid sending packets too large for the path. Blocking certain ICMP messages can create “small requests work, large requests hang” symptoms.

Inspect MTU with `ip link show`. A VPN, tunnel, or overlay network may require smaller effective payloads. Don't change MTU blindly: first diagnose the actual path.

### 3.2 What happens at a router?

When traffic goes from your laptop to a web server across the internet:

- The **destination IP** is the web server (unless a proxy is the destination or address translation changes it).
- The **destination Ethernet MAC on your first hop** is usually the local router's MAC, **not** the remote web server's MAC.
- Routers decrement IP TTL (IPv4) or Hop Limit (IPv6), consult routes, and send a new link-layer frame on the next hop.

This distinction explains why ARP is used for your local gateway rather than for every internet host.

---

## 4. IP addresses, subnetting, and IPv6

### 4.1 IPv4 address and prefix

An IPv4 address has **32 bits**. `192.168.10.77/26` represents an IP address together with a **26-bit network prefix**. The remaining `32 − 26 = 6` bits identify addresses within that subnet.

<img src="images/1004-subnetting.png" alt="How a /26 subnet splits an IPv4 address" width="675">

**Worked example: `192.168.10.77/26`**

1. `/26` means subnet mask `255.255.255.192`.
2. Last-octet subnet blocks are 64 addresses: `0–63`, `64–127`, `128–191`, `192–255`.
3. `77` falls in `64–127`, so the network address is **`192.168.10.64`**.
4. The subnet's broadcast address is **`192.168.10.127`**.
5. In a conventional IPv4 subnet, usable host addresses are **`.65` through `.126`** (62 addresses).
6. A **default gateway** is *not* implied by the prefix. It must be configured or learned separately.

| Prefix | Mask | Addresses | Usual usable IPv4 hosts* |
|---|---|---:|---:|
| `/24` | `255.255.255.0` | 256 | 254 |
| `/25` | `255.255.255.128` | 128 | 126 |
| `/26` | `255.255.255.192` | 64 | 62 |
| `/27` | `255.255.255.224` | 32 | 30 |
| `/30` | `255.255.255.252` | 4 | 2 |
| `/32` | `255.255.255.255` | 1 | 1 host address |

*Conventional shared subnets reserve network/broadcast addresses. Point-to-point `/31` links follow different rules; `/32` is one host address, not a conventional subnet with a broadcast address. Cloud providers can also reserve additional addresses.

Calculate on any machine with Python:

```bash
python3 - <<'PY'
import ipaddress
net = ipaddress.ip_interface('192.168.10.77/26').network
print('Network:', net)
print('Netmask:', net.netmask)
print('Broadcast:', net.broadcast_address)
print('Addresses:', net.num_addresses)
PY
```

### 4.2 Public, private, loopback, and link-local

| IPv4 range | Meaning |
|---|---|
| `10.0.0.0/8` | Private (RFC 1918) |
| `172.16.0.0/12` | Private (`172.16.x.x` through `172.31.x.x`) |
| `192.168.0.0/16` | Private |
| `127.0.0.0/8` | Loopback |
| `169.254.0.0/16` | IPv4 link-local; often appears when automatic configuration fails |
| `0.0.0.0/0` | Default-route destination prefix (matches all IPv4 addresses) |

Private addresses are **not directly routed on the public internet**. NAT commonly enables outbound IPv4 use, but private addressing and NAT alone are not security controls.

### 4.3 IPv6 essentials

IPv6 has **128-bit addresses**, written using hex groups, for example `2001:db8:abcd:10::25` (*documentation-only example prefix*). Zero groups can be compressed with `::` **once** in an address.

- `::1/128`: loopback.
- `fe80::/10`: link-local; interfaces usually have link-local IPv6 addresses. On multihomed hosts you may need an interface scope such as `%eth0` to select the link.
- `2000::/3`: global unicast address space (with allocation/use rules).
- `fc00::/7`: unique local address space (ULA).
- Common LAN prefix length is `/64` (not a universal requirement for every network).
- IPv6 uses **multicast**, not IPv4-style broadcast, and uses **ND** rather than ARP.
- An IPv6 host may learn prefix/router data from **router advertisements** and form addresses via **SLAAC**; DHCPv6 may also provide configuration.

IPv4 and IPv6 have separate addresses, routes, sockets (depending on application), and sometimes different firewall rules. A working IPv4 path does not prove IPv6 works, or vice versa.

---

## 5. Routing, gateways, and neighbor discovery

The **routing table** decides which interface/next hop receives an IP packet for a destination. Its entries commonly include destination prefix, gateway (`via`), outgoing device (`dev`), route metric, and preferred source address (`src`).

<img src="images/1005-routing.png" alt="How longest-prefix match chooses local, specific and default routes" width="675">

Example host: `eth0 = 192.168.10.20/24`:

```text
$ ip -4 route
192.168.10.0/24 dev eth0 proto kernel scope link src 192.168.10.20
10.20.0.0/16 via 192.168.10.2 dev eth0
 default via 192.168.10.1 dev eth0
```

For each destination:

| Destination | Matching route | Next action |
|---|---|---|
| `192.168.10.55` | `192.168.10.0/24` | Send directly on `eth0` after neighbor lookup |
| `10.20.5.8` | `10.20.0.0/16` | Send to gateway `192.168.10.2` |
| `8.8.8.8` | `0.0.0.0/0` (default) | Send to gateway `192.168.10.1` |

**Longest prefix wins** among routes eligible under the current policy: `/24` beats `/16`, which beats `/0`. For otherwise comparable routes, metrics can influence selection. On real hosts, Linux also supports **policy routing** (`ip rule`), multiple tables, routing marks, and source-specific behavior.

### 5.1 Inspect the route Linux would choose

```bash
ip -4 route
ip -6 route
ip route get 1.1.1.1
ip rule show
```

`ip route get` is often more useful than scanning route listings: it asks Linux to resolve a destination using the current routing policy and can show the outgoing interface, preferred source, and next hop. It is a **local lookup**, not proof that the remote host responds.

### 5.2 A gateway is not required for local destinations

On an ordinary LAN, hosts in the connected prefix can communicate directly using ARP/ND, without routing through the default gateway. For a remote IP, the host sends to the router's link-layer address. **Subnets and link-layer topology must actually agree**: matching address prefixes alone does not guarantee connectivity when clients are isolated, VLANs differ, or filtering applies.

### 5.3 TTL, traceroute, and asymmetric paths

IP packets contain a **TTL/Hop Limit** field to prevent indefinite loops. `traceroute`/`tracepath` use packets with limited TTL/hop limits to identify some intermediate routers. Intermediate devices may filter probes or answers, so `*` does not necessarily mean a hop is broken. The return path can differ from the outbound path.

---

## 6. DHCP, DNS, and name resolution

DHCP answers **“what network configuration should I use?”** DNS helps answer **“what address corresponds to this name?”** They are separate systems.

<img src="images/1006-dhcp_dns.png" alt="DHCP address acquisition and DNS name resolution" width="675">

### 6.1 DHCP and dynamic configuration

A typical DHCPv4 negotiation is often summarized as:

`DISCOVER → OFFER → REQUEST → ACK` (**DORA**).

The client receives a **lease** (with an expiration/renewal schedule) and may receive an address, subnet mask, gateway, DNS server addresses, and other options. Not all networks use DHCP: servers can be statically configured. For IPv6, router advertisements/SLAAC and DHCPv6 can be combined.

Common Linux network configuration managers include **NetworkManager** and **systemd-networkd**; server/cloud images may use **netplan** to generate lower-level configuration. Seeing an address via `ip` does not reveal where the configuration originated.

Read-only inspection (when available):

```bash
nmcli device status
nmcli connection show --active
networkctl status              # on systems using systemd-networkd
```

Do not edit `/etc/resolv.conf` or activate/disconnect connections as part of this lesson; those may be managed automatically and can sever remote access.

### 6.2 DNS records and cache

| Record | Meaning | Example |
|---|---|---|
| `A` | IPv4 address | `example.com → 192.0.2.10` |
| `AAAA` | IPv6 address | `example.com → 2001:db8::10` |
| `CNAME` | Alias to a canonical name | `www.example.com → another.example.net` |
| `MX` | Mail exchanger | Domain → mail host and priority |
| `TXT` | Arbitrary text | Domain verification / mail policy |
| `NS` | Authoritative nameservers for a zone | Zone → nameserver names |

**TTL (time to live)** controls how long compliant resolvers may cache a response. Address changes can appear inconsistent temporarily because caches have different remaining lifetimes.

### 6.3 Linux name resolution is not the same as raw DNS

<img src="images/1007-name_resolution.png" alt="NSS, hosts file, resolver and DNS query paths" width="675">

When an application uses the system resolver (`getaddrinfo()`), lookup is usually guided by **Name Service Switch (NSS)** policy in `/etc/nsswitch.conf` (`hosts:` line). Depending on configuration, the result may come from:

- `/etc/hosts` — local static mappings;
- `systemd-resolved` or another local resolver/cache;
- DNS servers;
- optional mDNS/LLMNR or other NSS modules.

A `dig` query focuses on DNS; `getent hosts` uses system name-service lookup. For IPv4/IPv6 address enumeration suitable for applications, `getent ahosts` is often informative. Differences between results can be legitimate.

```bash
getent hosts localhost
getent ahosts example.com
cat /etc/nsswitch.conf | grep '^hosts:'
ls -l /etc/resolv.conf
cat /etc/resolv.conf
resolvectl status              # when systemd-resolved is in use
resolvectl query example.com
# optional: dig example.com A; dig example.com AAAA
```

`/etc/resolv.conf` may point to `127.0.0.53` (a local systemd-resolved stub); this is **not** the upstream DNS server's public address. Some applications or proxies use their own resolver path.

### 6.4 DNS success is only the first diagnostic step

If `getent ahosts example.com` returns an address, that does not establish connectivity to `example.com:443`. DNS could be correct while routes, firewalls, TLS, or the HTTP server fail. Conversely, connecting to an IP address can work when DNS is broken.

---

## 7. TCP, UDP, ports, and the connection lifecycle

An IP address identifies a network-layer host endpoint. A **transport port** identifies a socket/service endpoint for **TCP or UDP** on that host. TCP `443` and UDP `443` are distinct ports. Common conventions: SSH TCP/22, DNS UDP/TCP 53, HTTP TCP/80, HTTPS TCP/443 (and HTTP/3 commonly UDP/443). The port number does not prove which application runs there.

### 7.1 TCP handshake: why a connection has states

<img src="images/1008-tcp_lifecycle.png" alt="TCP connection establishment, data transfer, and closing" width="675">

For a new TCP connection:

```text
Client                                 Server
SYN, seq=x --------------------------->  LISTEN
          <------------------------ SYN+ACK, seq=y, ack=x+1
ACK, ack=y+1 ------------------------->  ESTABLISHED
       <========= application data =========>
         FIN/ACK exchanges → CLOSED (one side may enter TIME_WAIT)
```

The client typically chooses an **ephemeral source port**, for example:

`192.168.10.20:51842 → 203.0.113.20:443`  (illustrative documentation IP)

A TCP connection is distinguished by transport protocol plus source/destination IP addresses and ports (commonly called a **5-tuple**: protocol + 4 endpoint fields). Multiple clients can connect to the same server listening port because their connection tuples differ.

**States often observed with `ss`:**

| TCP state | Meaning |
|---|---|
| `LISTEN` | Server socket is ready for incoming connection requests |
| `SYN-SENT` | Active opener has sent SYN |
| `SYN-RECV` | Passive opener has received SYN and is establishing the connection |
| `ESTAB` / `ESTABLISHED` | Bidirectional connection established |
| `CLOSE-WAIT` | Peer closed its sending side; local program has not closed yet |
| `TIME-WAIT` | Closed connection retained briefly to handle delayed segments and avoid ambiguity |

TCP guarantees an **ordered, reliable stream of bytes**, not message boundaries. If an application sends two `write()` calls, one peer `read()` is not guaranteed to return exactly one corresponding write. Applications must frame messages using lengths, delimiters, or a protocol such as HTTP.

TCP retransmits lost data, controls flow (receiver window), and reacts to congestion (congestion control). Packet loss can slow a connection without causing an immediate error. TCP alone provides **no encryption**.

### 7.2 UDP: datagrams rather than a stream

UDP is **connectionless at the protocol level** and sends individual datagrams. Delivery, order, and uniqueness are not guaranteed by UDP. It preserves datagram boundaries (unlike TCP), so applications can implement their own retry/reordering mechanisms. Typical UDP uses include DNS queries, media, VPN protocols, and QUIC. UDP is not “always faster”; performance depends on the application/protocol.

### 7.3 ICMP is neither TCP nor UDP

**ICMP** carries control/error messages and echo requests/replies (`ping`). It has no TCP/UDP service port. A firewall can block ICMP echo while allowing TCP traffic. ICMP can also be important for path MTU behavior and other network functions, so blindly blocking *all* ICMP can be harmful.

---

## 8. Linux sockets and service accessibility

A **socket** is a kernel object/end point that a process accesses through a **file descriptor**. For a TCP server, the broad API sequence is `socket()` → `bind()` → `listen()` → `accept()`; for a client, `socket()` → `connect()`. `read()/write()` or `send()/recv()` transfer data. The kernel demultiplexes inbound packets to the appropriate sockets.

<img src="images/1009-socket_binding.png" alt="The meaning of different socket binding addresses" width="675">

### 8.1 What exactly does an application bind to?

| Binding | Meaning |
|---|---|
| `127.0.0.1:8080` | Accepts TCP from IPv4 loopback only (same network namespace) |
| `192.168.10.20:8080` | Accepts traffic addressed to that local IPv4 address |
| `0.0.0.0:8080` | Wildcard: all local IPv4 addresses, **not** a remote URL to connect to |
| `[::1]:8080` | IPv6 loopback |
| `[::]:8080` | Wildcard IPv6; IPv4-mapped acceptance depends on `IPV6_V6ONLY` and settings |

Binding to wildcard **does not guarantee remote reachability**: the host might have no route, a firewall could drop packets, NAT port forwarding may be absent, or the application could be unhealthy. Conversely, a reverse proxy can expose a service that itself listens only on loopback.

### 8.2 Inspect with `ss`

```bash
ss -lnt                 # listening TCP, numeric addresses/ports
ss -lnu                 # UDP sockets bound locally (no TCP-style LISTEN state)
ss -tan                 # all TCP connection states
ss -lntp                # process info where visible/permitted
ss -ant 'sport = :8080' # TCP sockets using local source port 8080
```

Useful flags: `-l` listening, `-t` TCP, `-u` UDP, `-n` numeric, `-a` all, `-p` process, `-s` summary. On Linux `ss` generally supersedes `netstat` for socket inspection. Permissions can hide process identity.

### 8.3 Unix-domain sockets

Not all sockets use an IP and a port. **Unix-domain sockets** communicate between processes on the same host/namespace through a filesystem pathname or Linux abstract name. Examples include database or container-runtime control sockets.

```bash
ss -xl                       # listening Unix-domain stream sockets
ls -l /var/run 2>/dev/null   # many systems link /var/run to /run
```

Unix sockets can have filesystem permissions and often avoid an IP networking round trip. They are not reachable through a TCP port unless another service intentionally bridges them.

---

## 9. Firewalls, NAT, and network namespaces

### 9.1 Firewall filtering versus packet routing

A route answers **where a packet should go**. A firewall answers **whether it is allowed**, sometimes before or after forwarding. Linux uses the kernel **netfilter** framework, commonly configured with **nftables**, and on some systems iptables-compatible front ends or tools such as UFW/firewalld.

<img src="images/1010-firewall_nat.png" alt="Routing, firewall decisions, and source NAT" width="675">

Rules can match addresses, protocols, interfaces, ports, connection state, and other metadata. A **stateful firewall** may permit return traffic to an established connection without explicitly opening a broad inbound port. Filtering policy is not inferred solely from whether a socket is listening.

Read-only inspection *when installed and permitted*:

```bash
sudo nft list ruleset         # optional: requires privileges on most systems
sudo ufw status verbose      # optional, Ubuntu when UFW is installed
```

**Do not flush firewall rules or disable filtering to “test” connectivity**, especially over SSH. A blocked TCP connection can **time out** (silent packet drop) or be **refused/rejected** depending on filtering and target behavior.

### 9.2 SNAT, DNAT, and port forwarding

- **SNAT/MASQUERADE:** rewrites a source address (and possibly port), commonly on outbound traffic from private IPv4 networks.
- **DNAT/port forwarding:** rewrites destination address/port to forward a connection to an internal host/service.
- **Connection tracking:** remembers relevant flow state/translation so reply packets can be matched and translated back.

**Example:** your laptop `192.168.10.20:51842` accesses a public web server through home router `198.51.100.10`. The router may rewrite the source to `198.51.100.10:62001`, preserving a mapping for replies. The example addresses `198.51.100.0/24` and `203.0.113.0/24` are documentation-only ranges.

NAT changes addressing; it is **not encryption**, and it should not be confused with an authorization/security policy.

### 9.3 Containers are connected by networking, not magic

Linux **network namespaces** isolate interfaces, IP stacks, routes, firewall-related state, and socket/port namespaces. Containers often have their own network namespace; `127.0.0.1` inside the container refers to **the container's own loopback**.

<img src="images/1011-namespaces.png" alt="Network namespaces, veth pairs, bridge and container port mapping" width="675">

Typical bridge-based container setup:

```text
[container netns: eth0] <-- veth pair --> [host-side veth] -- [Linux bridge] -- host NIC
```

The host may route/NAT packets to external networks; published ports can expose a container's service via host-side forwarding. A service bound only to container `127.0.0.1` is generally **not reachable through ordinary bridge port publication** because packets arrive at the container's non-loopback interface. Pod, host-network, and Kubernetes CNI models can differ.

The **network namespace** is a key debugging boundary. Seeing `ss -lnt` in the host does not necessarily show a socket listening inside another network namespace. Likewise, `localhost` is context-specific.

---

## 10. Practical troubleshooting

A useful diagnosis follows the path from a symptom to the *first failing layer*. Avoid treating every error as “the network is down.”

<img src="images/1012-diagnostic_flow.png" alt="A layered network troubleshooting decision flow" width="675">

### 10.1 A repeatable investigation

**Step A — Clarify the target.** What exact hostname/IP, transport (`tcp`/`udp`), port, protocol (HTTP/SSH/DB), and network namespace are involved? Is it a local or remote client?

**Step B — Interface and addresses.**

```bash
ip -brief link
ip -brief address
ip -s link show
```

Check correct interface, administrative/carrier state, assigned address, and increasing errors/drops. Counters alone do not prove the root cause.

**Step C — Routing and neighbor.**

```bash
ip route get 1.1.1.1
ip route
ip neigh show
```

For a specific failing destination, replace `1.1.1.1` with its IP. Check that traffic uses the intended source address/interface/gateway. If the next hop is local, review ARP/ND results.

**Step D — Resolve the name.**

```bash
getent ahosts example.com
# optional: dig +short example.com A
```

If the hostname fails but numeric IP works, focus on resolver policy, DNS server reachability, incorrect search domains, or a stale cached result.

**Step E — Test transport/application.**

```bash
curl -v --connect-timeout 5 --max-time 15 https://example.com/
# optional: nc -vz -w 3 example.com 443
```

`curl -v` helps separate name lookup, TCP connect, TLS handshake/certificate validation, and HTTP response. A proxy may change the actual network path; inspect proxy environment/configuration if behavior is surprising.

**Step F — Inspect the listening server.**

```bash
ss -lntp
# if systemd service is known:
systemctl status YOUR-SERVICE.service --no-pager
journalctl -u YOUR-SERVICE.service -n 50 --no-pager
```

The service might listen only on `127.0.0.1`; it may not be running, may have failed startup, or may depend on a local reverse proxy. Check firewalls and NAT when the socket exists but remote access fails.

### 10.2 Interpret actual error classes

| Symptom | Likely layer(s) to inspect first | Interpretation / next step |
|---|---|---|
| `Could not resolve host` | Resolver / DNS / NSS | Query `getent`, resolver policy, active DNS servers |
| `Network is unreachable` | Routing / local config | No usable route (or policy); inspect `ip route get` |
| `No route to host` | Routing, neighbor, ICMP error, sometimes filtering | Not necessarily “missing route”; inspect next-hop reachability |
| `Connection refused` | Destination socket or active rejection | Host was reachable enough to receive a TCP RST or equivalent rejection; verify listener/bind |
| Connection timeout | Packet loss/filtering/path/remote | Silence can be caused by firewall drop, blackhole route, unreachable host |
| TLS certificate error | TLS / PKI / hostname / clock | Do not bypass validation; inspect requested name, trust, system time |
| HTTP `404` / `500` | Application | An HTTP responder answered: troubleshoot URL/app, not only network |
| Works with IP, not name | Resolution / virtual-host TLS | Different issue depending on whether hostname was needed for HTTP Host/SNI |
| Works on server, not remotely | Bind address, firewall, routing, NAT | Check `ss`, listening address, ingress policy, forwarding |
| Small requests work, large ones stall | MTU / PMTU / filtering / middleboxes | Check tunnel MTUs and ICMP “too big” handling |

A `curl` request that receives an HTTP `404` or `500` usually exits with status `0` unless `--fail` / `--fail-with-body` is used. An HTTP error is **not** the same kind of problem as TCP connection refusal.

### 10.3 Layered case studies

**Case 1 — A service works with `curl localhost:8080` on the server, but not from another machine.**

1. Check `ss -lntp` on the server. If it shows `127.0.0.1:8080`, the service is loopback-only.
2. If bound to a routable address, check server firewall, external network policy/security groups, routing, and NAT/port mapping.
3. Check from the remote client using the actual reachable address. Do not infer public reachability from local loopback tests.

**Case 2 — A database hostname resolves, but connections time out.**

1. `getent ahosts db.example.internal` proves only name lookup.
2. `ip route get <resolved-ip>` tests local forwarding choice.
3. Test the correct TCP port; if no response, inspect firewalls, private network paths, load balancers, and server bindings.
4. Once TCP works, investigate authentication/TLS/application protocol separately.

**Case 3 — App inside a container cannot reach a service at `127.0.0.1` on the host.**

The container's `127.0.0.1` is its *own* loopback. Use an appropriate host-reachable address, service discovery, shared namespace, or explicit host gateway mechanism; exact setup depends on runtime and orchestration.

**Case 4 — `ping` fails but HTTPS succeeds.**

ICMP echo could be blocked while TCP/443 and TLS/HTTP work. The application-specific check is the meaningful success criterion.

**Case 5 — TCP connects but the client reports an invalid certificate.**

Routing and transport succeeded. Focus on trusted issuer, certificate lifetime, hostname/SNI, interception proxies, and machine clock. `curl -k` suppresses verification and is **not** a production fix.

### 10.4 Packet capture: when higher-level inspection is insufficient

`tcpdump` can show **packet-level facts** such as SYN retransmissions, DNS packets, ICMP errors, and TCP resets (often requires elevated capture privileges).

```bash
# OPTIONAL — only where packet capture is permitted:
sudo tcpdump -ni any 'tcp port 443' -c 20
sudo tcpdump -ni any 'udp port 53 or tcp port 53' -c 20
```

Packet captures can contain private addresses, domain names, cookies, and other sensitive data. Capture narrowly, store securely, and do not publish raw captures without reviewing them. In HTTPS, encrypted application bodies are not readable simply because packets were captured.

---

## 11. Hands-on labs

**Practice rules:** use your normal user account; don't change routes, interfaces, firewall settings, or system DNS. All outputs shown in the lesson are illustrative. If a command is missing, identify which tool/package provides it rather than installing software during a read-only exercise. On a container, some interfaces/privileges/services are absent by design.

### Lab 1 — Inventory your machine and interface states

```bash
uname -s
ip -brief link
ip -brief address
ip -s link show
```

**Record:** interface names, which is loopback, non-loopback address/prefix, link operational state, RX/TX errors or drops. **Explain:** why `UP` and “internet works” are separate claims.

### Lab 2 — Discover the kernel's network view

```bash
ls /sys/class/net
cat /proc/net/dev
```

**Record:** interfaces listed, receive/transmit counters. **Explain:** why `/proc/net/dev` is a kernel interface and not a traditional file stored on a disk.

### Lab 3 — Decode real routes

```bash
ip -4 route
ip -6 route
ip rule show
ip route get 1.1.1.1
```

**Record:** default route if any, gateway, outgoing interface, selected source. **Explain:** difference between route *selection* and actual reachability. IPv6 output may be empty; no external access is required for a route lookup.

### Lab 4 — Predict longest-prefix matches

Use the *example* route table from §5 (do not install it). Predict routes to `192.168.10.55`, `10.20.5.8`, and `8.8.8.8`; identify the destination whose next hop is not a gateway.

### Lab 5 — Verify subnet calculations

```bash
python3 - <<'PY'
import ipaddress
for candidate in ['192.168.10.77/26', '10.20.30.40/24', '172.16.9.200/27']:
    iface = ipaddress.ip_interface(candidate)
    n = iface.network
    print(candidate, '-> network=', n, 'mask=', n.netmask,
          'broadcast=', n.broadcast_address, 'count=', n.num_addresses)
PY
```

**Predict** the network address of each prefix before executing. What is *not* determined by the prefix (e.g., default gateway)? `ipaddress` computes values but does not configure the interface.

### Lab 6 — Inspect ARP/ND

```bash
ip neigh show
ip -6 neigh show
```

**Record:** one neighbor and its state if present. If none, explain why a newly started namespace or idle interface might have an empty neighbor cache. Do not trigger packets to arbitrary LAN hosts.

### Lab 7 — Test loopback (only)

```bash
ping -c 3 127.0.0.1
getent hosts localhost
```

**Explain:** why these results establish neither internet connectivity nor DNS resolution for a public name. Some minimal environments disallow ICMP echo.

### Lab 8 — Compare resolver layers

```bash
getent hosts localhost
getent ahosts example.com
ls -l /etc/resolv.conf
cat /etc/resolv.conf
grep '^hosts:' /etc/nsswitch.conf
# Optional, if installed and configured:
resolvectl status
# Optional, if installed:
dig example.com A
```

**Explain:** why `getent` and `dig` may differ; why a local stub address in `resolv.conf` does not indicate upstream DNS servers. Public lookups can be unavailable or restricted.

### Lab 9 — Inspect TCP/UDP sockets

```bash
ss -lnt
ss -lnu
ss -tan
ss -s
```

**Record:** local binding addresses, ports, and one TCP state if any. **Explain:** why a UDP socket isn't a TCP `LISTEN` state and why binding to `0.0.0.0` is not proof of reachability.

### Lab 10 — Start a controlled local HTTP service

Requires Python 3 and an available loopback port. Use the *same Bash session* for all commands:

```bash
(
  work_dir=$(mktemp -d) || exit 1
  cd "$work_dir" || exit 1
  printf 'Hello over loopback\n' > index.html
  python3 -m http.server 8765 --bind 127.0.0.1 > server.log 2>&1 &
  server_pid=$!
  trap 'kill "$server_pid" 2>/dev/null || true' EXIT
  sleep 1
  ss -lnt | grep ':8765'
  curl -v --max-time 5 http://127.0.0.1:8765/
  cat server.log
  kill "$server_pid" 2>/dev/null || true
  wait "$server_pid" 2>/dev/null || true
  printf 'Temporary workspace: %s\n' "$work_dir"
)
```

The parentheses run the lab in a **subshell**, so your original working directory and variables are preserved. The `trap` stops the server on normal completion or interruption. If port `8765` is already in use, choose an unused high port in both commands. **Observe:** your process creates a listening TCP socket; `curl` is a second process with its own connection; HTTP is served over TCP over IP loopback. **Security:** do not bind to `0.0.0.0` merely to experiment on a shared host. To clean up the directory afterward, remove only the specific temporary workspace printed by the lab, after checking its path.

### Lab 11 — Observe an intentional connection refusal

After stopping the server in Lab 10 (provided nothing else uses the port):

```bash
curl -v --connect-timeout 2 --max-time 4 http://127.0.0.1:8765/
printf 'curl status: %s\n' "$?"
```

**Explain:** why `Connection refused` differs from a DNS failure or a timeout. If a process has taken the port, the result will differ: always verify with `ss`.

### Lab 12 — Separate name lookup, TCP, TLS, and HTTP

Optional, requires internet egress:

```bash
getent ahosts example.com
curl -v --connect-timeout 5 --max-time 15 https://example.com/
```

**Find in verbose output:** resolved addresses, chosen IP, connect step, TLS protocol/certificate outcome, HTTP status. **Explain:** why an HTTP `404` is still an application response.

### Lab 13 — Investigate routes versus HTTP failures

For an address/host you are authorized to test:

```bash
ip route get 1.1.1.1
# Optional, if installed and permitted:
tracepath 1.1.1.1
```

**Explain:** why `ip route get` can succeed even when the destination is unreachable, and why traceroute stars are not conclusive evidence of a failed hop.

### Lab 14 — Recognize service-binding scope from examples

For each, answer **“can a remote IPv4 host directly contact this listener through an interface?”** (assuming no proxy/forwarding):

```text
A: 127.0.0.1:5432
B: 192.168.10.20:5432
C: 0.0.0.0:5432
D: [::1]:5432
```

Explain why even `B` and `C` do not guarantee a remote client will succeed.

### Lab 15 — Troubleshooting mini-scenarios

Decide your **first two read-only checks** for each scenario:

1. Web hostname doesn't resolve, but an IP appears reachable.
2. Server responds from its own loopback, but not from a different laptop.
3. VPN client has an address but sends traffic through the wrong interface.
4. `ss` shows a listener; remote TCP times out.
5. A container tries to contact the host through `localhost`.
6. TCP connects, then HTTPS fails with a certificate error.

### Lab 16 — Inspect a container's network namespace (if applicable)

Inside an existing container (no new container required):

```bash
ip -brief address
ip route
ss -lnt
cat /proc/self/net/route
```

Compare with the *host* results if permitted. **Explain:** why `localhost`, socket listings, route tables, and interface names can differ despite containers sharing the Linux kernel.

### Lab 17 — Optional service/log/packet inspection

On a system where you have permission:

```bash
systemctl status systemd-resolved --no-pager
journalctl -u systemd-resolved -n 30 --no-pager
# If systemd-resolved isn't present, inspect the resolver/service in use.
```

Optionally inspect packets *only if authorized* using one of the `tcpdump` examples from §10.4. **Explain:** which tool best tests name lookup, which tests listener presence, and which reveals actual packet exchanges.

---

## 12. Command reference

These commands are inspection-first. Tool presence and privileges vary by Linux environment. Examples intentionally avoid persistent system modification.

| Question | Command | Interpretation / caution |
|---|---|---|
| Which interfaces exist? | `ip -br link` | Administrative/link states, not internet health |
| Which IPs are assigned? | `ip -br addr` | Addresses + prefix lengths |
| Link packet counters? | `ip -s link` | Counters can be transient or device-dependent |
| Detailed interface metadata? | `ip -d link show` | MTU, kind, flags |
| IPv4 routes? | `ip -4 route` | Main table view; policy routes may differ |
| IPv6 routes? | `ip -6 route` | Separate IPv6 routing information |
| Chosen path for an IP? | `ip route get 1.1.1.1` | Local kernel decision, not remote ping |
| Policy-routing rules? | `ip rule` | Advanced multi-table routing |
| MAC/neighbor mapping? | `ip neigh` | ARP/ND cache; STALE is often normal |
| Loopback ICMP test? | `ping -c 3 127.0.0.1` | Not an internet or TCP check |
| Trace some route hops? | `tracepath example.com` | Optional package; ICMP may be filtered |
| System hostname lookup? | `getent ahosts example.com` | Follows system name-service policy |
| Read host mappings? | `cat /etc/hosts` | Local override entries |
| Resolver NSS policy? | `grep '^hosts:' /etc/nsswitch.conf` | Order/modules for name lookups |
| Resolver configuration? | `ls -l /etc/resolv.conf` | Could be managed symlink |
| Resolver status? | `resolvectl status` | Only when systemd-resolved is used |
| Raw DNS A record? | `dig example.com A` | Optional; DNS query rather than full NSS |
| Open TCP listeners? | `ss -lnt` | Local socket binding only |
| Open UDP sockets? | `ss -lnu` | UDP bound socket; not TCP LISTEN |
| All TCP states? | `ss -tan` | Includes ESTAB/TIME-WAIT/etc. |
| Listener processes? | `ss -lntp` | PID may be hidden by permissions |
| Unix sockets? | `ss -xl` | Local IPC endpoints |
| Test HTTP/TLS? | `curl -v --max-time 15 https://example.com/` | Shows stages and errors |
| HTTP headers only? | `curl -I https://example.com/` | HEAD request; server may handle differently |
| Test TCP port? | `nc -vz -w 3 HOST PORT` | Optional; success only proves a TCP connection |
| Network manager status? | `nmcli device status` | NetworkManager-specific |
| systemd-networkd status? | `networkctl status` | systemd-networkd-specific |
| Find relevant service logs? | `journalctl -u SERVICE -n 50` | Only if journald used/readable |
| Packet capture? | `sudo tcpdump -ni any 'tcp port 443'` | Optional, privileged, sensitive data |
| Firewall rules? | `sudo nft list ruleset` | Optional, privileged and read-only |

### Commands that **change** network state (awareness only)

You may see `ip addr add`, `ip link set`, `ip route add`, `nmcli connection modify`, `nft add rule`, or `systemctl restart NetworkManager` in real operations. They are **not** in the default labs because changing an address, route, firewall, or network manager on a remote host can immediately terminate your SSH connection. Learn read-only observation first, then practice changes in an isolated VM or disposable namespace.

---

## 13. Knowledge check and answers

Try the questions before reading the key.

### Questions

1. Why isn't `ping` enough to prove HTTPS works?
2. What differs between an IP address and a MAC address?
3. Why does a host ARP for the *gateway* rather than a remote public server?
4. What do `UP`, carrier state, and an assigned IP each tell you?
5. What is a network namespace, and what does `127.0.0.1` mean inside a container?
6. For `192.168.10.77/26`, give network, broadcast, conventional host range.
7. What is the IPv4 prefix length and mask for a network with 64 addresses?
8. Does a subnet prefix determine which address is the gateway?
9. What route wins: `/24`, `/16`, or `/0`, when all match under the same policy?
10. Does `ip route get` establish a working path to the remote host?
11. Why can a neighbor-table entry be `STALE` without being broken?
12. How do DHCP and DNS solve different problems?
13. Why may `getent hosts` and `dig` disagree?
14. What does `127.0.0.53` in `resolv.conf` often mean?
15. TCP: what do SYN, SYN+ACK, ACK establish?
16. Does TCP preserve application message boundaries?
17. How do TCP and UDP differ in delivery guarantees and framing?
18. What is a client ephemeral port? Can many clients use one server port?
19. What does `ss -lnt` show and what does it *not* prove?
20. What is the difference between `127.0.0.1:8080` and `0.0.0.0:8080`?
21. How are routing, firewall rules, and NAT different?
22. What's the difference between SNAT and DNAT?
23. Why might IPv4 work while IPv6 fails?
24. What does a TCP `Connection refused` usually imply compared with a timeout?
25. If an HTTP server returns 500, which networking layers are already sufficiently functional for an HTTP response to arrive?
26. What can packet capture establish that a successful `ip route get` cannot?
27. How do MTU and MSS differ?
28. Why might large HTTPS requests fail while small ones work?
29. Why does TCP/443 success not guarantee the TLS handshake succeeds?
30. Why can a host `ss` output fail to show a listener running inside a container?

### Answer key (concise)

1. ICMP echo, DNS, TCP/UDP transport, TLS, and HTTP are different checks.
2. IP is network-layer routing identity; MAC is next-hop link-layer framing identity.
3. The packet goes to the local router for remote destinations; ARP resolves that next hop.
4. Enabled interface, operational link condition, and layer-3 configuration are distinct.
5. Isolated networking view; `127.0.0.1` is the container namespace's loopback.
6. Network `192.168.10.64`, broadcast `.127`, conventional hosts `.65–.126`.
7. `/26`, mask `255.255.255.192`.
8. No; gateway comes from configuration or network policy.
9. `/24` (longest matching prefix).
10. No; it shows a kernel route decision, not remote response.
11. The cache may simply lack recent reachability confirmation.
12. DHCP configures interfaces; DNS supplies name-to-record lookup.
13. NSS/hosts/caches/mDNS may affect `getent`; `dig` queries DNS.
14. A local systemd-resolved stub resolver, not necessarily an upstream DNS server.
15. Establish a TCP connection and exchange initial sequence synchronization.
16. No: TCP is an ordered byte stream.
17. TCP is reliable ordered stream; UDP is best-effort datagrams with preserved boundaries.
18. A temporary client source port; yes, distinct tuples allow many simultaneous connections.
19. Locally bound TCP listening sockets; not firewall or remote reachability.
20. Only IPv4 loopback versus wildcard on all local IPv4 addresses.
21. Forwarding choice; allow/deny/filter policy; rewrite source/destination addresses/ports.
22. Source address translation versus destination address translation.
23. Separate addresses, routes, filtering, and family-specific service bindings.
24. Refusal usually indicates a reset/explicit rejection; timeout indicates no timely response.
25. Enough DNS (if used), network, transport, and HTTP exchange to receive an application-level response.
26. Whether packets are actually observed, retransmitted, reset, or rejected at the capture point.
27. MTU is link IP-packet capacity; MSS is TCP payload per segment.
28. Path-MTU/ICMP filtering, tunnel overhead, or middlebox issues (among other causes).
29. TLS trust/hostname/protocol negotiation is separate from establishing TCP.
30. Sockets can be isolated in another network namespace.

---

## 14. Glossary and references

**ARP:** IPv4-to-link-layer neighbor lookup on suitable local networks.  
**CIDR:** Prefix-length representation of IP networks, e.g. `/24`.  
**DHCP:** Dynamic network configuration distribution.  
**DNS:** Naming system mapping domain names to resource records.  
**Gateway:** Next-hop router used by a route.  
**ICMP:** IP control and diagnostic message protocol.  
**IP:** Network-layer addressing and packet delivery protocol family.  
**MAC:** Link-layer address, commonly Ethernet interface identifier.  
**MTU/MSS:** Link-layer IP-packet size limit / TCP data payload size.  
**NAT:** Translation of packet addresses/ports.  
**NSS:** Linux name-service lookup framework integrating sources such as files and DNS.  
**Network namespace:** Kernel isolation boundary for networking state.  
**Port:** TCP/UDP transport endpoint number.  
**Route:** Kernel forwarding decision rule for destinations.  
**Socket:** Process-facing communication endpoint managed by the kernel.  
**TCP/UDP:** Reliable byte-stream transport / best-effort datagram transport.  
**TLS:** Cryptographic protocol used in HTTPS to secure communications.

### Further reading (authoritative)

- Linux `ip(7)` — https://man7.org/linux/man-pages/man7/ip.7.html
- Linux `tcp(7)` — https://man7.org/linux/man-pages/man7/tcp.7.html
- Linux `udp(7)` — https://man7.org/linux/man-pages/man7/udp.7.html
- `ss(8)` — https://man7.org/linux/man-pages/man8/ss.8.html
- `network_namespaces(7)` — https://man7.org/linux/man-pages/man7/network_namespaces.7.html
- `resolvectl(1)` — https://man7.org/linux/man-pages/man1/resolvectl.1.html
- `ip-route(8)` — https://man7.org/linux/man-pages/man8/ip-route.8.html
- Practical local manual pages: `man ip`, `man ip-route`, `man ip-neighbour`, `man ss`, `man getent`, `man curl`.

**Next lesson connection:** Linux firewalling and network isolation can be explored more deeply through netfilter/nftables, routing policy, network namespaces, bridge networking, and Kubernetes networking. The same layered diagnostic method applies to VMs, containers, and cloud networks.
