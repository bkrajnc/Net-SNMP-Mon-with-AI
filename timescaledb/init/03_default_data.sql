--
-- PostgreSQL database dump
--

\restrict OXzodSJhrV317xedLHWSnx07FrBMdwiwi9iJPUP8Y5LegxUyEolWmMapReYPdJ8

-- Dumped from database version 16.13
-- Dumped by pg_dump version 16.13

SET statement_timeout = 0;
SET lock_timeout = 0;
SET idle_in_transaction_session_timeout = 0;
SET client_encoding = 'UTF8';
SET standard_conforming_strings = on;
SELECT pg_catalog.set_config('search_path', '', false);
SET check_function_bodies = false;
SET xmloption = content;
SET client_min_messages = warning;
SET row_security = off;

--
-- Data for Name: notification_config; Type: TABLE DATA; Schema: public; Owner: -
--

COPY public.notification_config (key, value) FROM stdin;
email_pass	CHANGE_ME
telegram_token	CHANGE_ME
email_port	587
webhook_enabled	false
webhook_url	
webhook_type	generic
email_enabled	true
email_host	CHANGE_ME
email_user	CHANGE_ME
email_from	CHANGE_ME
email_to	CHANGE_ME
telegram_enabled	true
telegram_chat_id	CHANGE_ME
cooldown	1800
\.


--
-- Data for Name: oid_categories; Type: TABLE DATA; Schema: public; Owner: -
--

COPY public.oid_categories (id, name, icon, sort) FROM stdin;
1	System	🖥	1
2	CPU	⚡	2
3	Memory	🧠	3
4	Storage	💾	4
5	Interface	🔌	5
6	Network	🌐	6
7	Wireless	📡	7
9	Custom	⚙	99
8	Environment	🌡	8
\.


--
-- Data for Name: oid_templates; Type: TABLE DATA; Schema: public; Owner: -
--

COPY public.oid_templates (id, category_id, name, oid, mib, unit, description, vendor, is_table, multiplier, created_at) FROM stdin;
6	2	CPU Load (HOST-RES)	1.3.6.1.2.1.25.3.3.1.2	HOST-RESOURCES-MIB	%	hrProcessorLoad - obremenitev CPU	generic	f	1	2026-04-26 15:30:53.568071+00
11	2	Cisco CPU 5sec	1.3.6.1.4.1.9.2.1.56.0	OLD-CISCO-CPU-MIB	%	Cisco CPU 5 sekund	cisco	f	1	2026-04-26 15:30:53.568071+00
12	2	Cisco CPU 1min	1.3.6.1.4.1.9.2.1.57.0	OLD-CISCO-CPU-MIB	%	Cisco CPU 1 minuta	cisco	f	1	2026-04-26 15:30:53.568071+00
13	2	Cisco CPU 5min	1.3.6.1.4.1.9.2.1.58.0	OLD-CISCO-CPU-MIB	%	Cisco CPU 5 minut	cisco	f	1	2026-04-26 15:30:53.568071+00
14	2	MikroTik CPU Load	1.3.6.1.4.1.14988.1.1.3.14.0	MIKROTIK-MIB	%	MikroTik CPU obremenitev	mikrotik	f	1	2026-04-26 15:30:53.568071+00
16	3	Total RAM	1.3.6.1.2.1.25.2.2.0	HOST-RESOURCES-MIB	bytes	hrMemorySize - skupni RAM	generic	f	1	2026-04-26 15:30:53.568071+00
20	3	Cisco Free Memory	1.3.6.1.4.1.9.9.48.1.1.1.5.1	CISCO-ENHANCED-MEMPOOL-MIB	bytes	Cisco prosti pomnilnik	cisco	f	1	2026-04-26 15:30:53.568071+00
21	3	Cisco Used Memory	1.3.6.1.4.1.9.9.48.1.1.1.6.1	CISCO-ENHANCED-MEMPOOL-MIB	bytes	Cisco zaseden pomnilnik	cisco	f	1	2026-04-26 15:30:53.568071+00
22	3	MikroTik Free Memory	1.3.6.1.4.1.14988.1.1.3.5.0	MIKROTIK-MIB	bytes	MikroTik prosti RAM	mikrotik	f	1	2026-04-26 15:30:53.568071+00
23	3	MikroTik Total Memory	1.3.6.1.4.1.14988.1.1.3.4.0	MIKROTIK-MIB	bytes	MikroTik skupni RAM	mikrotik	f	1	2026-04-26 15:30:53.568071+00
24	4	Disk Used (HOST-RES)	1.3.6.1.2.1.25.2.3.1.6	HOST-RESOURCES-MIB	blocks	hrStorageUsed - zaseden disk (tabela)	generic	f	1	2026-04-26 15:30:53.568071+00
25	4	Disk Size (HOST-RES)	1.3.6.1.2.1.25.2.3.1.5	HOST-RESOURCES-MIB	blocks	hrStorageSize - velikost diska (tabela)	generic	f	1	2026-04-26 15:30:53.568071+00
37	6	TCP Curr Estab	1.3.6.1.2.1.6.9.0	TCP-MIB		tcpCurrEstab - trenutne TCP povezave	generic	f	1	2026-04-26 15:30:53.568071+00
39	7	MikroTik Signal	1.3.6.1.4.1.14988.1.1.1.2.1.3.1	MIKROTIK-MIB	dBm	WiFi signal strength	mikrotik	f	1	2026-04-26 15:30:53.568071+00
40	7	MikroTik TX Rate	1.3.6.1.4.1.14988.1.1.1.2.1.11.1	MIKROTIK-MIB	bps	WiFi TX hitrost	mikrotik	f	1	2026-04-26 15:30:53.568071+00
41	7	MikroTik CCQ	1.3.6.1.4.1.14988.1.1.1.2.1.10.1	MIKROTIK-MIB	%	WiFi CCQ kakovost povezave	mikrotik	f	1	2026-04-26 15:30:53.568071+00
42	8	Cisco Temp Inlet	1.3.6.1.4.1.9.9.13.1.3.1.3	CISCO-ENVMON-MIB	°C	Cisco temperatura inlet	cisco	f	1	2026-04-26 15:30:53.568071+00
43	8	Extreme Temp	1.3.6.1.4.1.1916.1.1.1.8.0	EXTREME-SYSTEM-MIB	°C	Extreme temperatura	extreme	f	1	2026-04-26 15:30:53.568071+00
44	8	MikroTik Voltage	1.3.6.1.4.1.14988.1.1.3.8.0	MIKROTIK-MIB	V	MikroTik napajalna napetost	mikrotik	f	1	2026-04-26 15:30:53.568071+00
45	8	MikroTik Temperature	1.3.6.1.4.1.14988.1.1.3.10.0	MIKROTIK-MIB	°C	MikroTik temperatura	mikrotik	f	1	2026-04-26 15:30:53.568071+00
15	2	cpu_extreme	1.3.6.1.4.1.1916.1.32.1.2.0	EXTREME-SOFTWARE-MONITOR-MIB	%	Extreme CPU 5 sekund	extreme	f	1	2026-04-26 15:30:53.568071+00
4	1	sysLocation	1.3.6.1.2.1.1.6.0	RFC1213-MIB		System location	generic	f	1	2026-04-26 15:30:53.568071+00
3	1	system_name	1.3.6.1.2.1.1.5.0	RFC1213-MIB		System name	generic	f	1	2026-04-26 15:30:53.568071+00
29	5	ifOutErrors	1.3.6.1.2.1.2.2.1.20	IF-MIB		Outbound errors	generic	f	1	2026-04-26 15:30:53.568071+00
30	5	interface_speed	1.3.6.1.2.1.2.2.1.5	IF-MIB	bps	Interface speed	generic	f	1	2026-04-26 15:30:53.568071+00
35	6	ip_out_requests	1.3.6.1.2.1.4.10.0	IP-MIB		IP packets sent	generic	f	1	2026-04-26 15:30:53.568071+00
28	5	ifInErrors	1.3.6.1.2.1.2.2.1.14	IF-MIB		Inbound errors	generic	f	1	2026-04-26 15:30:53.568071+00
36	6	tcp_active_opens	1.3.6.1.2.1.6.5.0	TCP-MIB		TCP active opens	generic	f	1	2026-04-26 15:30:53.568071+00
38	6	udp_in_datagrams	1.3.6.1.2.1.7.1.0	UDP-MIB		UDP datagrams received	generic	f	1	2026-04-26 15:30:53.568071+00
34	6	ip_in_receives	1.3.6.1.2.1.4.3.0	IP-MIB		IP packets received	generic	f	1	2026-04-26 15:30:53.568071+00
5	1	sysContact	1.3.6.1.2.1.1.4.0	RFC1213-MIB		System contact	generic	f	1	2026-04-26 15:30:53.568071+00
65	9	sysServices	1.3.6.1.2.1.1.7.0	\N		System services	generic	f	1	2026-04-26 20:12:27.743349+00
924	9	ipDefaultTTL	1.3.6.1.2.1.4.2.0	\N		IP default TTL	generic	f	1	2026-04-26 20:12:29.851932+00
17	3	mem_used	1.3.6.1.4.1.2021.4.11.0	UCD-SNMP-MIB	KB	RAM used	linux	f	1	2026-04-26 15:30:53.568071+00
1063	9	udp_out_datagrams	1.3.6.1.2.1.7.4.0	\N		UDP datagrams sent	generic	f	1	2026-04-26 20:12:30.220585+00
1053	9	tcp_passive_opens	1.3.6.1.2.1.6.6.0	\N		TCP passive opens	generic	f	1	2026-04-26 20:12:30.190973+00
1057	9	tcp_out_segs	1.3.6.1.2.1.6.11.0	\N		TCP segments sent	generic	f	1	2026-04-26 20:12:30.203161+00
27	5	if_out_octets	1.3.6.1.2.1.2.2.1.16	IF-MIB	bytes		generic	t	1	2026-04-26 15:30:53.568071+00
32	5	if_in_hc	1.3.6.1.2.1.31.1.1.1.6	IF-MIB	bytes	ifHCInOctets - 64bit vhodni bajti	generic	t	1	2026-04-26 15:30:53.568071+00
33	5	if_out_hc	1.3.6.1.2.1.31.1.1.1.10	IF-MIB	bytes	ifHCOutOctets - 64bit izhodni bajti	generic	t	1	2026-04-26 15:30:53.568071+00
1952	9	snmpInTotalSetVars	1.3.6.1.2.1.11.14.0	\N		SNMP total set variables	generic	f	1	2026-04-28 15:31:10.369472+00
1959	9	snmpOutTooBigs	1.3.6.1.2.1.11.21.0	\N		SNMP too big responses	generic	f	1	2026-04-28 15:31:10.390731+00
1940	9	snmp_in_total_requests	1.3.6.1.2.1.11.1.0	\N		SNMP requests received	generic	f	1	2026-04-28 15:31:10.334924+00
1941	9	snmp_in_total_responses	1.3.6.1.2.1.11.2.0	\N		SNMP responses sent	generic	f	1	2026-04-28 15:31:10.337734+00
1943	9	snmp_in_bad_community_names	1.3.6.1.2.1.11.4.0	\N		SNMP bad community names	generic	f	1	2026-04-28 15:31:10.343726+00
1944	9	snmp_in_bad_community_uses	1.3.6.1.2.1.11.5.0	\N		SNMP bad community uses	generic	f	1	2026-04-28 15:31:10.346571+00
1966	9	snmpInTraps	1.3.6.1.2.1.11.29.0	\N		SNMP inbound traps	generic	f	1	2026-04-28 15:31:10.411917+00
19	3	mem_cached	1.3.6.1.4.1.2021.4.15.0	UCD-SNMP-MIB	KB	RAM cached	linux	f	1	2026-04-26 15:30:53.568071+00
3905	8	iLO Temp Table	1.3.6.1.4.1.232.6.2.6.8.1.4	CPQHLTH-MIB	°C	Vse temperature (tabela)	hpilo	t	1	2026-04-29 08:53:36.347831+00
3906	8	iLO Temp Names	1.3.6.1.4.1.232.6.2.6.8.1.3	CPQHLTH-MIB		Imena senzorjev temp	hpilo	t	1	2026-04-29 08:53:36.347831+00
3899	8	iLO Fan Status	1.3.6.1.4.1.232.6.2.6.7.1.9	CPQHLTH-MIB		Fan status tabela	hpilo	t	1	2026-04-29 08:53:36.347831+00
3900	8	iLO Fan Speed	1.3.6.1.4.1.232.6.2.6.7.1.12	CPQHLTH-MIB	%	Fan hitrost %	hpilo	t	1	2026-04-29 08:53:36.347831+00
3901	8	iLO PSU Status	1.3.6.1.4.1.232.6.2.9.3.1.4	CPQHLTH-MIB		Power supply status	hpilo	t	1	2026-04-29 08:53:36.347831+00
3902	8	iLO PSU Capacity	1.3.6.1.4.1.232.6.2.9.3.1.7	CPQHLTH-MIB	W	PSU kapaciteta	hpilo	t	1	2026-04-29 08:53:36.347831+00
3904	3	iLO Mem Total	1.3.6.1.4.1.232.6.2.14.4.0	CPQHLTH-MIB	MB	Skupni RAM	hpilo	f	1	2026-04-29 08:53:36.347831+00
5740	\N	swap_total	1.3.6.1.4.1.2021.4.3.0	\N	KB	Swap total	linux	f	1	2026-05-14 19:49:42.754004+00
5741	\N	swap_free	1.3.6.1.4.1.2021.4.4.0	\N	KB	Swap free	linux	f	1	2026-05-14 19:49:42.755843+00
13206	6	disk_path	1.3.6.1.4.1.2021.9.1.2	\N		Disk path	linux	t	1	2026-05-20 19:28:54.794722+00
5148	\N	VMware CPU Count	1.3.6.1.4.1.6876.1.1.0	\N		Število fizičnih CPU	vmware	f	1	2026-05-11 19:35:45.26696+00
5149	\N	VMware CPU Speed MHz	1.3.6.1.4.1.6876.1.2.0	\N	MHz	Hitrost CPU v MHz	vmware	f	1	2026-05-11 19:35:45.26696+00
5150	\N	VMware Memory MB	1.3.6.1.4.1.6876.1.4.0	\N	MB	Skupni RAM v MB	vmware	f	1	2026-05-11 19:35:45.26696+00
5151	\N	VMware VM Count	1.3.6.1.4.1.6876.1.5.0	\N		Število VM-ov	vmware	f	1	2026-05-11 19:35:45.26696+00
5152	\N	VMware Running VMs	1.3.6.1.4.1.6876.1.6.0	\N		Število delujočih VM-ov	vmware	f	1	2026-05-11 19:35:45.26696+00
5153	\N	VMware Host CPU Cores	1.3.6.1.4.1.6876.3.1.1.0	\N		Število CPU jeder	vmware	f	1	2026-05-11 19:35:45.26696+00
5154	\N	VMware Host RAM Total	1.3.6.1.4.1.6876.3.2.1.0	\N	MB	Skupni RAM	vmware	f	1	2026-05-11 19:35:45.26696+00
5155	\N	VMware Host RAM Used	1.3.6.1.4.1.6876.3.2.2.0	\N	MB	Uporabljen RAM	vmware	f	1	2026-05-11 19:35:45.26696+00
5156	\N	VMware Host RAM Free	1.3.6.1.4.1.6876.3.2.3.0	\N	MB	Prost RAM	vmware	f	1	2026-05-11 19:35:45.26696+00
5157	\N	VMware VM Name	1.3.6.1.4.1.6876.2.1.1.2	\N		Ime VM-a	vmware	t	1	2026-05-11 19:35:45.26696+00
5158	\N	VMware VM OS	1.3.6.1.4.1.6876.2.1.1.4	\N		OS VM-a	vmware	t	1	2026-05-11 19:35:45.26696+00
5159	\N	VMware VM RAM MB	1.3.6.1.4.1.6876.2.1.1.5	\N	MB	RAM VM-a	vmware	t	1	2026-05-11 19:35:45.26696+00
5160	\N	VMware VM Power State	1.3.6.1.4.1.6876.2.1.1.6	\N		Stanje napajanja	vmware	t	1	2026-05-11 19:35:45.26696+00
5161	\N	VMware VM Status	1.3.6.1.4.1.6876.2.1.1.8	\N		Status VM-a	vmware	t	1	2026-05-11 19:35:45.26696+00
5162	\N	VMware VM CPU Count	1.3.6.1.4.1.6876.2.1.1.9	\N		Število CPU	vmware	t	1	2026-05-11 19:35:45.26696+00
5163	\N	VMware VM UUID	1.3.6.1.4.1.6876.2.1.1.10	\N		UUID VM-a	vmware	t	1	2026-05-11 19:35:45.26696+00
5171	\N	ifIndex	1.3.6.1.2.1.2.2.1.1	\N		Interface index	ubiquiti	t	1	2026-05-14 19:30:22.422058+00
5177	\N	ifAdminStatus	1.3.6.1.2.1.2.2.1.7	\N		Interface admin status	ubiquiti	t	1	2026-05-14 19:30:22.436804+00
5180	\N	ifInUcastPkts	1.3.6.1.2.1.2.2.1.11	\N		Interface inbound unicast packets	ubiquiti	t	1	2026-05-14 19:30:22.443102+00
5183	\N	ifOutUcastPkts	1.3.6.1.2.1.2.2.1.17	\N		Interface outbound unicast packets	ubiquiti	t	1	2026-05-14 19:30:22.449212+00
31	5	if_status	1.3.6.1.2.1.2.2.1.8	IF-MIB			generic	f	1	2026-04-26 15:30:53.568071+00
5191	\N	ifName	1.3.6.1.2.1.31.1.1.1.1	\N		Interface names	ubiquiti	t	1	2026-05-14 19:31:38.704001+00
5174	\N	interface_mtu	1.3.6.1.2.1.2.2.1.4	\N	bytes	Interface MTU	ubiquiti	t	1	2026-05-14 19:30:22.430078+00
5176	\N	interface_mac_address	1.3.6.1.2.1.2.2.1.6	\N		Interface MAC address	ubiquiti	t	1	2026-05-14 19:30:22.434803+00
26	5	if_in_octets	1.3.6.1.2.1.2.2.1.10	IF-MIB	bytes		generic	t	1	2026-04-26 15:30:53.568071+00
5200	\N	ifInDiscards	1.3.6.1.2.1.2.2.1.13	\N		Inbound discards	ubiquiti	t	1	2026-05-14 19:31:38.722027+00
5201	\N	ifOutDiscards	1.3.6.1.2.1.2.2.1.19	\N		Outbound discards	ubiquiti	t	1	2026-05-14 19:31:38.72511+00
1951	9	snmpInTotalReqVars	1.3.6.1.2.1.11.13.0	\N		SNMP total request variables	generic	f	1	2026-04-28 15:31:10.366654+00
1967	9	snmpOutTraps	1.3.6.1.2.1.11.30.0	\N		SNMP outbound traps	generic	f	1	2026-04-28 15:31:10.41477+00
5173	\N	interface_type	1.3.6.1.2.1.2.2.1.3	\N		Interface type	ubiquiti	t	1	2026-05-14 19:30:22.427069+00
1056	9	tcp_in_segs	1.3.6.1.2.1.6.10.0	\N		TCP segments received	generic	f	1	2026-04-26 20:12:30.200438+00
923	9	ip_forwarding	1.3.6.1.2.1.4.1.0	\N		IP forwarding status	generic	f	1	2026-04-26 20:12:29.849446+00
1942	9	snmp_in_bad_versions	1.3.6.1.2.1.11.3.0	\N		SNMP bad version errors	generic	f	1	2026-04-28 15:31:10.340845+00
66	9	interface_count	1.3.6.1.2.1.2.1.0	\N		Number of network interfaces	generic	f	1	2026-04-26 20:12:27.748301+00
5758	\N	load_5min	1.3.6.1.4.1.2021.10.1.3.2	\N		Load avg 5min	linux	f	1	2026-05-14 19:49:42.786242+00
13207	6	disk_total_kb	1.3.6.1.4.1.2021.9.1.6	\N	KB	Disk total KB	linux	t	1	2026-05-20 19:28:54.794722+00
5831	\N	radio_2g_cu_total	1.3.6.1.4.1.41112.1.6.1.2.1.6.1	\N	%		generic	f	1	2026-05-14 19:49:42.913743+00
5837	\N	radio_2g_cu_self	1.3.6.1.4.1.41112.1.6.1.2.1.7.1	\N	%		generic	f	1	2026-05-14 19:49:42.924031+00
5849	\N	radio_2g_noise	1.3.6.1.4.1.41112.1.6.1.2.1.9.1	\N	dBm		generic	f	1	2026-05-14 19:49:42.944384+00
5819	\N	ubnt_wlstat_channel_idx_2g	1.3.6.1.4.1.41112.1.6.1.2.1.4.1	\N			generic	f	1	2026-05-14 19:49:42.893602+00
5820	\N	ubnt_wlstat_channel_idx_5g	1.3.6.1.4.1.41112.1.6.1.2.1.4.2	\N			generic	f	1	2026-05-14 19:49:42.895284+00
5879	\N	ubnt_wlstat_tx_bytes_2g	1.3.6.1.4.1.41112.1.6.1.2.1.14.1	\N	bytes		generic	f	1	2026-05-14 19:49:42.995854+00
5885	\N	ubnt_wlstat_rx_bytes	1.3.6.1.4.1.41112.1.6.1.2.1.15.1	\N	bytes		generic	f	1	2026-05-14 19:49:43.008804+00
5880	\N	ubnt_wlstat_tx_bytes_5g	1.3.6.1.4.1.41112.1.6.1.2.1.14.2	\N	bytes		generic	f	1	2026-05-14 19:49:42.997596+00
5867	\N	ubnt_wlstat_txbytes_2g	1.3.6.1.4.1.41112.1.6.1.2.1.12.1	\N			ubiquiti	f	1	2026-05-14 19:49:42.975222+00
5868	\N	ubnt_wlstat_txbytes_5g	1.3.6.1.4.1.41112.1.6.1.2.1.12.2	\N			ubiquiti	f	1	2026-05-14 19:49:42.976876+00
1	1	system_description	1.3.6.1.2.1.1.1.0	RFC1213-MIB		System description	generic	f	1	2026-04-26 15:30:53.568071+00
5825	\N	radio_2g_txpower	1.3.6.1.4.1.41112.1.6.1.2.1.5.1	\N	dBm		generic	f	1	2026-05-14 19:49:42.903744+00
6703	\N	bss_clients	1.3.6.1.4.1.41112.1.6.1.4.1.5	\N			ubiquiti	t	1	2026-05-14 19:59:58.555407+00
5826	\N	radio_5g_txpower	1.3.6.1.4.1.41112.1.6.1.2.1.5.2	\N	dBm		generic	f	1	2026-05-14 19:49:42.905405+00
5172	\N	if_descr	1.3.6.1.2.1.2.2.1.2	\N			ubiquiti	t	1	2026-05-14 19:30:22.424756+00
5832	\N	radio_5g_cu_total	1.3.6.1.4.1.41112.1.6.1.2.1.6.2	\N	%		generic	f	1	2026-05-14 19:49:42.915416+00
5838	\N	radio_5g_cu_self	1.3.6.1.4.1.41112.1.6.1.2.1.7.2	\N	%		generic	f	1	2026-05-14 19:49:42.925756+00
5850	\N	radio_5g_noise	1.3.6.1.4.1.41112.1.6.1.2.1.9.2	\N	dBm		generic	f	1	2026-05-14 19:49:42.946124+00
6704	\N	bss_tx_bytes	1.3.6.1.4.1.41112.1.6.1.4.1.3	\N	bytes		ubiquiti	t	1	2026-05-14 19:59:58.566442+00
6705	\N	bss_rx_bytes	1.3.6.1.4.1.41112.1.6.1.4.1.4	\N	bytes		ubiquiti	t	1	2026-05-14 19:59:58.570239+00
5886	\N	ubnt_wlstat_rx_bytes_5g	1.3.6.1.4.1.41112.1.6.1.2.1.15.2	\N	bytes		generic	f	1	2026-05-14 19:49:43.010591+00
13208	6	disk_avail_kb	1.3.6.1.4.1.2021.9.1.7	\N	KB	Disk available KB	linux	t	1	2026-05-20 19:28:54.794722+00
13209	6	disk_used_pct	1.3.6.1.4.1.2021.9.1.9	\N	%	Disk used %	linux	t	1	2026-05-20 19:28:54.794722+00
13210	3	proc_count	1.3.6.1.2.1.25.1.6.0	\N		Število procesov	linux	f	1	2026-05-20 19:28:54.794722+00
2	1	sys_uptime	1.3.6.1.2.1.1.3.0	RFC1213-MIB	s	System uptime	generic	f	1	2026-04-26 15:30:53.568071+00
7	2	cpu_user	1.3.6.1.4.1.2021.11.9.0	UCD-SNMP-MIB	%	CPU user %	linux	f	1	2026-04-26 15:30:53.568071+00
8	2	cpu_system	1.3.6.1.4.1.2021.11.10.0	UCD-SNMP-MIB	%	CPU system %	linux	f	1	2026-04-26 15:30:53.568071+00
9	2	cpu_idle	1.3.6.1.4.1.2021.11.11.0	UCD-SNMP-MIB	%	CPU idle %	linux	f	1	2026-04-26 15:30:53.568071+00
10	2	load_1min	1.3.6.1.4.1.2021.10.1.3.1	UCD-SNMP-MIB		Load avg 1min	linux	f	1	2026-04-26 15:30:53.568071+00
5759	\N	load_15min	1.3.6.1.4.1.2021.10.1.3.3	\N		Load avg 15min	linux	f	1	2026-05-14 19:49:42.788061+00
18	3	mem_total	1.3.6.1.4.1.2021.4.5.0	UCD-SNMP-MIB	KB	RAM total	linux	f	1	2026-04-26 15:30:53.568071+00
5743	\N	mem_free	1.3.6.1.4.1.2021.4.6.0	\N	KB	RAM free	linux	f	1	2026-05-14 19:49:42.759489+00
\.


--
-- Data for Name: system_settings; Type: TABLE DATA; Schema: public; Owner: -
--

COPY public.system_settings (key, value, updated_at) FROM stdin;
syslog_retention_days	90	2026-05-28 19:25:54.538409+00
metrics_retention_days	30	2026-05-28 19:25:54.541945+00
alerts_retention_days	180	2026-05-28 19:25:54.54318+00
notify_log_retention_days	90	2026-05-28 19:25:54.544698+00
log_compress_days	30	2026-05-28 19:25:54.54594+00
anthropic_api_key	REMOVED_API_KEY	2026-05-28 19:25:54.547598+00
backup_keep_last	5	2026-05-28 19:25:54.549478+00
backup_schedule	manual	2026-05-28 19:25:54.550758+00
\.


--
-- Name: oid_categories_id_seq; Type: SEQUENCE SET; Schema: public; Owner: -
--

SELECT pg_catalog.setval('public.oid_categories_id_seq', 14, true);


--
-- Name: oid_templates_id_seq; Type: SEQUENCE SET; Schema: public; Owner: -
--

SELECT pg_catalog.setval('public.oid_templates_id_seq', 13211, true);


--
-- PostgreSQL database dump complete
--

\unrestrict OXzodSJhrV317xedLHWSnx07FrBMdwiwi9iJPUP8Y5LegxUyEolWmMapReYPdJ8

--
-- PostgreSQL database dump
--

\restrict seJF2ljKcKYd1L7k3btFoaiu3KeUFBH83qssZMDMxRCNPfKxC54c5jd4HyE6nJL

-- Dumped from database version 16.13
-- Dumped by pg_dump version 16.13

SET statement_timeout = 0;
SET lock_timeout = 0;
SET idle_in_transaction_session_timeout = 0;
SET client_encoding = 'UTF8';
SET standard_conforming_strings = on;
SELECT pg_catalog.set_config('search_path', '', false);
SET check_function_bodies = false;
SET xmloption = content;
SET client_min_messages = warning;
SET row_security = off;

--
-- Data for Name: oid_monitoring_whitelist; Type: TABLE DATA; Schema: public; Owner: -
--

COPY public.oid_monitoring_whitelist (oid_prefix, reason) FROM stdin;
1.3.6.1.2.1.1.3	System uptime
1.3.6.1.2.1.2.2.1.8	Interface status
1.3.6.1.2.1.31.1.1.1.6	Interface in traffic HC
1.3.6.1.2.1.31.1.1.1.10	Interface out traffic HC
1.3.6.1.2.1.2.2.1.10	Interface in octets
1.3.6.1.2.1.2.2.1.16	Interface out octets
1.3.6.1.2.1.25.3.3.1.2	CPU load HR
1.3.6.1.2.1.25.2.3.1.6	Memory used HR
1.3.6.1.2.1.25.2.3.1.5	Memory size HR
1.3.6.1.4.1.1916.1.32	Extreme CPU/Memory
1.3.6.1.4.1.14988	Mikrotik specifics
1.3.6.1.4.1.9.9.109	Cisco CPU
1.3.6.1.4.1.9.2.1	Cisco memory
1.3.6.1.2.1.47	Entity MIB (hardware)
\.


--
-- Data for Name: oid_value_maps; Type: TABLE DATA; Schema: public; Owner: -
--

COPY public.oid_value_maps (id, vendor, metric_name, value_map) FROM stdin;
1	hpilo	iLO Fan Status	{"1": "Other", "2": "OK", "3": "Degraded", "4": "Failed"}
2	hpilo	iLO PSU Status	{"1": "Other", "2": "OK", "3": "Degraded", "4": "Failed", "5": "Not Present"}
3	hpilo	iLO Overall Health	{"1": "Other", "2": "OK", "3": "Degraded", "4": "Failed"}
4	hpilo	iLO Fan Speed	{"unit": "%", "numeric": true}
5	generic	if_status	{"1": "up", "2": "down", "3": "testing", "4": "unknown", "5": "dormant", "6": "notPresent", "7": "lowerLayerDown"}
\.


--
-- Data for Name: syslog_rules; Type: TABLE DATA; Schema: public; Owner: -
--

COPY public.syslog_rules (id, name, description, enabled, device_id, severity_max, facility, app_name, match_type, match_pattern, alert_severity, alert_type, notify, create_alert, cooldown_sec, is_advanced, created_at, updated_at, source_ip) FROM stdin;
4	syslog alarm		f	\N	2	\N		contains	Port 21 link down	critical	syslog	t	t	300	f	2026-05-18 16:54:53.342915+00	2026-05-19 04:37:03.059097+00	CHANGE_ME
\.


--
-- Name: oid_value_maps_id_seq; Type: SEQUENCE SET; Schema: public; Owner: -
--

SELECT pg_catalog.setval('public.oid_value_maps_id_seq', 5, true);


--
-- Name: syslog_rules_id_seq; Type: SEQUENCE SET; Schema: public; Owner: -
--

SELECT pg_catalog.setval('public.syslog_rules_id_seq', 4, true);


--
-- PostgreSQL database dump complete
--

\unrestrict seJF2ljKcKYd1L7k3btFoaiu3KeUFBH83qssZMDMxRCNPfKxC54c5jd4HyE6nJL

