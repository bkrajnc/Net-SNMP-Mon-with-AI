--
-- PostgreSQL database dump
--

\restrict 3wJmzxfAhJaP87Eod9u80IX20wk0Cwz2cgweQCIjhKH4v9thSgp4WQm4qECejRk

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

SET default_tablespace = '';

SET default_table_access_method = heap;

--
-- Name: ai_device_analysis; Type: TABLE; Schema: public; Owner: -
--

CREATE TABLE IF NOT EXISTS public.ai_device_analysis (
    device_id integer NOT NULL,
    analysis jsonb NOT NULL,
    created_at timestamp with time zone DEFAULT now()
);


--
-- Name: ai_device_svg; Type: TABLE; Schema: public; Owner: -
--

CREATE TABLE IF NOT EXISTS public.ai_device_svg (
    device_id integer NOT NULL,
    svg_data text NOT NULL,
    created_at timestamp with time zone DEFAULT now()
);


--
-- Name: device_dashboard; Type: TABLE; Schema: public; Owner: -
--

CREATE TABLE IF NOT EXISTS public.device_dashboard (
    id integer NOT NULL,
    device_id integer,
    layout jsonb DEFAULT '[]'::jsonb NOT NULL,
    updated_at timestamp with time zone DEFAULT now()
);


--
-- Name: device_dashboard_id_seq; Type: SEQUENCE; Schema: public; Owner: -
--

CREATE SEQUENCE public.device_dashboard_id_seq
    AS integer
    START WITH 1
    INCREMENT BY 1
    NO MINVALUE
    NO MAXVALUE
    CACHE 1;


--
-- Name: device_dashboard_id_seq; Type: SEQUENCE OWNED BY; Schema: public; Owner: -
--

ALTER SEQUENCE public.device_dashboard_id_seq OWNED BY public.device_dashboard.id;


--
-- Name: device_oids; Type: TABLE; Schema: public; Owner: -
--

CREATE TABLE IF NOT EXISTS public.device_oids (
    id integer NOT NULL,
    device_id integer NOT NULL,
    oid_template_id integer,
    custom_name character varying(128),
    custom_oid character varying(256),
    custom_unit character varying(32),
    enabled boolean DEFAULT true,
    created_at timestamp with time zone DEFAULT now(),
    tier smallint DEFAULT 1
);


--
-- Name: device_oids_id_seq; Type: SEQUENCE; Schema: public; Owner: -
--

CREATE SEQUENCE public.device_oids_id_seq
    AS integer
    START WITH 1
    INCREMENT BY 1
    NO MINVALUE
    NO MAXVALUE
    CACHE 1;


--
-- Name: device_oids_id_seq; Type: SEQUENCE OWNED BY; Schema: public; Owner: -
--

ALTER SEQUENCE public.device_oids_id_seq OWNED BY public.device_oids.id;


--
-- Name: device_templates; Type: TABLE; Schema: public; Owner: -
--

CREATE TABLE IF NOT EXISTS public.device_templates (
    device_id integer NOT NULL,
    template_id integer NOT NULL,
    applied_at timestamp with time zone DEFAULT now()
);


--
-- Name: device_thresholds; Type: TABLE; Schema: public; Owner: -
--

CREATE TABLE IF NOT EXISTS public.device_thresholds (
    id integer NOT NULL,
    device_id integer NOT NULL,
    metric_name character varying(128) NOT NULL,
    threshold_hi double precision,
    threshold_lo double precision,
    severity character varying(16) DEFAULT 'warning'::character varying,
    enabled boolean DEFAULT true,
    created_at timestamp with time zone DEFAULT now()
);


--
-- Name: device_thresholds_id_seq; Type: SEQUENCE; Schema: public; Owner: -
--

CREATE SEQUENCE public.device_thresholds_id_seq
    AS integer
    START WITH 1
    INCREMENT BY 1
    NO MINVALUE
    NO MAXVALUE
    CACHE 1;


--
-- Name: device_thresholds_id_seq; Type: SEQUENCE OWNED BY; Schema: public; Owner: -
--

ALTER SEQUENCE public.device_thresholds_id_seq OWNED BY public.device_thresholds.id;


--
-- Name: device_widgets; Type: TABLE; Schema: public; Owner: -
--

CREATE TABLE IF NOT EXISTS public.device_widgets (
    id integer NOT NULL,
    device_id integer,
    metric_name character varying(256) NOT NULL,
    widget_type character varying(32) DEFAULT 'status'::character varying NOT NULL,
    "position" integer DEFAULT 0,
    width integer DEFAULT 1,
    label character varying(128),
    settings jsonb DEFAULT '{}'::jsonb,
    created_at timestamp with time zone DEFAULT now()
);


--
-- Name: device_widgets_id_seq; Type: SEQUENCE; Schema: public; Owner: -
--

CREATE SEQUENCE public.device_widgets_id_seq
    AS integer
    START WITH 1
    INCREMENT BY 1
    NO MINVALUE
    NO MAXVALUE
    CACHE 1;


--
-- Name: device_widgets_id_seq; Type: SEQUENCE OWNED BY; Schema: public; Owner: -
--

ALTER SEQUENCE public.device_widgets_id_seq OWNED BY public.device_widgets.id;


--
-- Name: discovered_oids; Type: TABLE; Schema: public; Owner: -
--

CREATE TABLE IF NOT EXISTS public.discovered_oids (
    id integer NOT NULL,
    device_id integer NOT NULL,
    oid character varying(256) NOT NULL,
    oid_name text,
    sample_value text,
    value_type character varying(32),
    selected boolean DEFAULT false,
    metric_name character varying(128),
    unit character varying(32),
    category character varying(64),
    created_at timestamp with time zone DEFAULT now()
);


--
-- Name: TABLE discovered_oids; Type: COMMENT; Schema: public; Owner: -
--

COMMENT ON TABLE public.discovered_oids IS 'Net-SNMPMon: Results of the SNMP walk wizard for unknown devices';


--
-- Name: discovered_oids_id_seq; Type: SEQUENCE; Schema: public; Owner: -
--

CREATE SEQUENCE public.discovered_oids_id_seq
    AS integer
    START WITH 1
    INCREMENT BY 1
    NO MINVALUE
    NO MAXVALUE
    CACHE 1;


--
-- Name: discovered_oids_id_seq; Type: SEQUENCE OWNED BY; Schema: public; Owner: -
--

ALTER SEQUENCE public.discovered_oids_id_seq OWNED BY public.discovered_oids.id;


--
-- Name: discovery_results; Type: TABLE; Schema: public; Owner: -
--

CREATE TABLE IF NOT EXISTS public.discovery_results (
    id integer NOT NULL,
    device_id integer,
    oid character varying(256) NOT NULL,
    raw_value text,
    category character varying(64),
    selected boolean DEFAULT false,
    created_at timestamp with time zone DEFAULT now()
);


--
-- Name: discovery_results_id_seq; Type: SEQUENCE; Schema: public; Owner: -
--

CREATE SEQUENCE public.discovery_results_id_seq
    AS integer
    START WITH 1
    INCREMENT BY 1
    NO MINVALUE
    NO MAXVALUE
    CACHE 1;


--
-- Name: discovery_results_id_seq; Type: SEQUENCE OWNED BY; Schema: public; Owner: -
--

ALTER SEQUENCE public.discovery_results_id_seq OWNED BY public.discovery_results.id;


--
-- Name: home_dashboard; Type: TABLE; Schema: public; Owner: -
--

CREATE TABLE IF NOT EXISTS public.home_dashboard (
    id integer NOT NULL,
    layout jsonb DEFAULT '[]'::jsonb NOT NULL,
    updated_at timestamp with time zone DEFAULT now()
);


--
-- Name: interface_names; Type: TABLE; Schema: public; Owner: -
--

CREATE TABLE IF NOT EXISTS public.interface_names (
    id integer NOT NULL,
    device_id integer NOT NULL,
    if_index character varying(32) NOT NULL,
    if_descr character varying(256),
    if_name character varying(128),
    if_alias character varying(256),
    if_speed bigint,
    if_type integer,
    updated_at timestamp with time zone DEFAULT now()
);


--
-- Name: interface_names_id_seq; Type: SEQUENCE; Schema: public; Owner: -
--

CREATE SEQUENCE public.interface_names_id_seq
    AS integer
    START WITH 1
    INCREMENT BY 1
    NO MINVALUE
    NO MAXVALUE
    CACHE 1;


--
-- Name: interface_names_id_seq; Type: SEQUENCE OWNED BY; Schema: public; Owner: -
--

ALTER SEQUENCE public.interface_names_id_seq OWNED BY public.interface_names.id;


--
-- Name: monitoring_templates; Type: TABLE; Schema: public; Owner: -
--

CREATE TABLE IF NOT EXISTS public.monitoring_templates (
    id integer NOT NULL,
    name character varying(128) NOT NULL,
    description text,
    vendor character varying(64),
    device_type character varying(64),
    is_public boolean DEFAULT true,
    created_by integer,
    created_at timestamp with time zone DEFAULT now(),
    updated_at timestamp with time zone DEFAULT now()
);


--
-- Name: monitoring_templates_id_seq; Type: SEQUENCE; Schema: public; Owner: -
--

CREATE SEQUENCE public.monitoring_templates_id_seq
    AS integer
    START WITH 1
    INCREMENT BY 1
    NO MINVALUE
    NO MAXVALUE
    CACHE 1;


--
-- Name: monitoring_templates_id_seq; Type: SEQUENCE OWNED BY; Schema: public; Owner: -
--

ALTER SEQUENCE public.monitoring_templates_id_seq OWNED BY public.monitoring_templates.id;


--
-- Name: notification_config; Type: TABLE; Schema: public; Owner: -
--

CREATE TABLE IF NOT EXISTS public.notification_config (
    key character varying(64) NOT NULL,
    value text
);


--
-- Name: notification_log; Type: TABLE; Schema: public; Owner: -
--

CREATE TABLE IF NOT EXISTS public.notification_log (
    id integer NOT NULL,
    device_id integer,
    alert_type character varying(64),
    channel character varying(32),
    message text,
    success boolean,
    sent_at timestamp with time zone DEFAULT now()
);


--
-- Name: notification_log_id_seq; Type: SEQUENCE; Schema: public; Owner: -
--

CREATE SEQUENCE public.notification_log_id_seq
    AS integer
    START WITH 1
    INCREMENT BY 1
    NO MINVALUE
    NO MAXVALUE
    CACHE 1;


--
-- Name: notification_log_id_seq; Type: SEQUENCE OWNED BY; Schema: public; Owner: -
--

ALTER SEQUENCE public.notification_log_id_seq OWNED BY public.notification_log.id;


--
-- Name: oid_categories; Type: TABLE; Schema: public; Owner: -
--

CREATE TABLE IF NOT EXISTS public.oid_categories (
    id integer NOT NULL,
    name character varying(64) NOT NULL,
    icon character varying(16),
    sort integer DEFAULT 0
);


--
-- Name: oid_categories_id_seq; Type: SEQUENCE; Schema: public; Owner: -
--

CREATE SEQUENCE public.oid_categories_id_seq
    AS integer
    START WITH 1
    INCREMENT BY 1
    NO MINVALUE
    NO MAXVALUE
    CACHE 1;


--
-- Name: oid_categories_id_seq; Type: SEQUENCE OWNED BY; Schema: public; Owner: -
--

ALTER SEQUENCE public.oid_categories_id_seq OWNED BY public.oid_categories.id;


--
-- Name: oid_monitoring_whitelist; Type: TABLE; Schema: public; Owner: -
--

CREATE TABLE IF NOT EXISTS public.oid_monitoring_whitelist (
    oid_prefix text NOT NULL,
    reason text
);


--
-- Name: oid_templates; Type: TABLE; Schema: public; Owner: -
--

CREATE TABLE IF NOT EXISTS public.oid_templates (
    id integer NOT NULL,
    category_id integer,
    name character varying(128) NOT NULL,
    oid character varying(256) NOT NULL,
    mib character varying(128),
    unit character varying(32),
    description text,
    vendor character varying(64) DEFAULT 'generic'::character varying,
    is_table boolean DEFAULT false,
    multiplier double precision DEFAULT 1.0,
    created_at timestamp with time zone DEFAULT now()
);


--
-- Name: oid_templates_id_seq; Type: SEQUENCE; Schema: public; Owner: -
--

CREATE SEQUENCE public.oid_templates_id_seq
    AS integer
    START WITH 1
    INCREMENT BY 1
    NO MINVALUE
    NO MAXVALUE
    CACHE 1;


--
-- Name: oid_templates_id_seq; Type: SEQUENCE OWNED BY; Schema: public; Owner: -
--

ALTER SEQUENCE public.oid_templates_id_seq OWNED BY public.oid_templates.id;


--
-- Name: oid_value_maps; Type: TABLE; Schema: public; Owner: -
--

CREATE TABLE IF NOT EXISTS public.oid_value_maps (
    id integer NOT NULL,
    vendor character varying(64) NOT NULL,
    metric_name character varying(128) NOT NULL,
    value_map jsonb NOT NULL
);


--
-- Name: oid_value_maps_id_seq; Type: SEQUENCE; Schema: public; Owner: -
--

CREATE SEQUENCE public.oid_value_maps_id_seq
    AS integer
    START WITH 1
    INCREMENT BY 1
    NO MINVALUE
    NO MAXVALUE
    CACHE 1;


--
-- Name: oid_value_maps_id_seq; Type: SEQUENCE OWNED BY; Schema: public; Owner: -
--

ALTER SEQUENCE public.oid_value_maps_id_seq OWNED BY public.oid_value_maps.id;


--
-- Name: syslog_rule_hits; Type: TABLE; Schema: public; Owner: -
--

CREATE TABLE IF NOT EXISTS public.syslog_rule_hits (
    rule_id integer NOT NULL,
    last_hit timestamp with time zone DEFAULT now(),
    hit_count bigint DEFAULT 1
);


--
-- Name: syslog_rules; Type: TABLE; Schema: public; Owner: -
--

CREATE TABLE IF NOT EXISTS public.syslog_rules (
    id integer NOT NULL,
    name character varying(128) NOT NULL,
    description text,
    enabled boolean DEFAULT true,
    device_id integer,
    severity_max smallint,
    facility smallint,
    app_name character varying(48),
    match_type character varying(16) DEFAULT 'contains'::character varying,
    match_pattern text,
    alert_severity character varying(16) DEFAULT 'warning'::character varying,
    alert_type character varying(64) DEFAULT 'syslog'::character varying,
    notify boolean DEFAULT true,
    create_alert boolean DEFAULT true,
    cooldown_sec integer DEFAULT 300,
    is_advanced boolean DEFAULT false,
    created_at timestamp with time zone DEFAULT now(),
    updated_at timestamp with time zone DEFAULT now(),
    source_ip character varying(45)
);


--
-- Name: syslog_rules_id_seq; Type: SEQUENCE; Schema: public; Owner: -
--

CREATE SEQUENCE public.syslog_rules_id_seq
    AS integer
    START WITH 1
    INCREMENT BY 1
    NO MINVALUE
    NO MAXVALUE
    CACHE 1;


--
-- Name: syslog_rules_id_seq; Type: SEQUENCE OWNED BY; Schema: public; Owner: -
--

ALTER SEQUENCE public.syslog_rules_id_seq OWNED BY public.syslog_rules.id;


--
-- Name: system_settings; Type: TABLE; Schema: public; Owner: -
--

CREATE TABLE IF NOT EXISTS public.system_settings (
    key text NOT NULL,
    value text NOT NULL,
    updated_at timestamp with time zone DEFAULT now()
);


--
-- Name: template_dashboard; Type: TABLE; Schema: public; Owner: -
--

CREATE TABLE IF NOT EXISTS public.template_dashboard (
    template_id integer NOT NULL,
    layout jsonb DEFAULT '[]'::jsonb NOT NULL
);


--
-- Name: template_oids; Type: TABLE; Schema: public; Owner: -
--

CREATE TABLE IF NOT EXISTS public.template_oids (
    id integer NOT NULL,
    template_id integer,
    oid_template_id integer,
    threshold_warn double precision,
    threshold_crit double precision,
    graph_type character varying(32) DEFAULT 'line'::character varying,
    display_order smallint DEFAULT 0
);


--
-- Name: template_oids_id_seq; Type: SEQUENCE; Schema: public; Owner: -
--

CREATE SEQUENCE public.template_oids_id_seq
    AS integer
    START WITH 1
    INCREMENT BY 1
    NO MINVALUE
    NO MAXVALUE
    CACHE 1;


--
-- Name: template_oids_id_seq; Type: SEQUENCE OWNED BY; Schema: public; Owner: -
--

ALTER SEQUENCE public.template_oids_id_seq OWNED BY public.template_oids.id;


--
-- Name: topology_edges; Type: TABLE; Schema: public; Owner: -
--

CREATE TABLE IF NOT EXISTS public.topology_edges (
    id text NOT NULL,
    from_id integer NOT NULL,
    to_id integer NOT NULL,
    label text,
    link_type text DEFAULT 'manual'::text,
    created_at timestamp without time zone DEFAULT now(),
    from_if_idx text,
    to_if_idx text,
    from_if_name text,
    to_if_name text
);


--
-- Name: topology_nodes; Type: TABLE; Schema: public; Owner: -
--

CREATE TABLE IF NOT EXISTS public.topology_nodes (
    device_id integer NOT NULL,
    x integer DEFAULT 0,
    y integer DEFAULT 0,
    updated_at timestamp without time zone DEFAULT now(),
    icon_url text
);


--
-- Name: vendor_profiles; Type: TABLE; Schema: public; Owner: -
--

CREATE TABLE IF NOT EXISTS public.vendor_profiles (
    id integer NOT NULL,
    oid_prefix character varying(128) NOT NULL,
    vendor character varying(64) NOT NULL,
    os_name character varying(64),
    device_type character varying(64),
    description text,
    icon_name character varying(64) DEFAULT 'generic'::character varying,
    created_at timestamp with time zone DEFAULT now()
);


--
-- Name: TABLE vendor_profiles; Type: COMMENT; Schema: public; Owner: -
--

COMMENT ON TABLE public.vendor_profiles IS 'Net-SNMPMon: Vendor auto-detection based on sysObjectID';


--
-- Name: vendor_profiles_id_seq; Type: SEQUENCE; Schema: public; Owner: -
--

CREATE SEQUENCE public.vendor_profiles_id_seq
    AS integer
    START WITH 1
    INCREMENT BY 1
    NO MINVALUE
    NO MAXVALUE
    CACHE 1;


--
-- Name: vendor_profiles_id_seq; Type: SEQUENCE OWNED BY; Schema: public; Owner: -
--

ALTER SEQUENCE public.vendor_profiles_id_seq OWNED BY public.vendor_profiles.id;


--
-- Name: device_dashboard id; Type: DEFAULT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.device_dashboard ALTER COLUMN id SET DEFAULT nextval('public.device_dashboard_id_seq'::regclass);


--
-- Name: device_oids id; Type: DEFAULT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.device_oids ALTER COLUMN id SET DEFAULT nextval('public.device_oids_id_seq'::regclass);


--
-- Name: device_thresholds id; Type: DEFAULT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.device_thresholds ALTER COLUMN id SET DEFAULT nextval('public.device_thresholds_id_seq'::regclass);


--
-- Name: device_widgets id; Type: DEFAULT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.device_widgets ALTER COLUMN id SET DEFAULT nextval('public.device_widgets_id_seq'::regclass);


--
-- Name: discovered_oids id; Type: DEFAULT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.discovered_oids ALTER COLUMN id SET DEFAULT nextval('public.discovered_oids_id_seq'::regclass);


--
-- Name: discovery_results id; Type: DEFAULT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.discovery_results ALTER COLUMN id SET DEFAULT nextval('public.discovery_results_id_seq'::regclass);


--
-- Name: interface_names id; Type: DEFAULT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.interface_names ALTER COLUMN id SET DEFAULT nextval('public.interface_names_id_seq'::regclass);


--
-- Name: monitoring_templates id; Type: DEFAULT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.monitoring_templates ALTER COLUMN id SET DEFAULT nextval('public.monitoring_templates_id_seq'::regclass);


--
-- Name: notification_log id; Type: DEFAULT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.notification_log ALTER COLUMN id SET DEFAULT nextval('public.notification_log_id_seq'::regclass);


--
-- Name: oid_categories id; Type: DEFAULT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.oid_categories ALTER COLUMN id SET DEFAULT nextval('public.oid_categories_id_seq'::regclass);


--
-- Name: oid_templates id; Type: DEFAULT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.oid_templates ALTER COLUMN id SET DEFAULT nextval('public.oid_templates_id_seq'::regclass);


--
-- Name: oid_value_maps id; Type: DEFAULT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.oid_value_maps ALTER COLUMN id SET DEFAULT nextval('public.oid_value_maps_id_seq'::regclass);


--
-- Name: syslog_rules id; Type: DEFAULT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.syslog_rules ALTER COLUMN id SET DEFAULT nextval('public.syslog_rules_id_seq'::regclass);


--
-- Name: template_oids id; Type: DEFAULT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.template_oids ALTER COLUMN id SET DEFAULT nextval('public.template_oids_id_seq'::regclass);


--
-- Name: vendor_profiles id; Type: DEFAULT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.vendor_profiles ALTER COLUMN id SET DEFAULT nextval('public.vendor_profiles_id_seq'::regclass);


--
-- Name: ai_device_analysis ai_device_analysis_pkey; Type: CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.ai_device_analysis
    ADD CONSTRAINT ai_device_analysis_pkey PRIMARY KEY (device_id);


--
-- Name: ai_device_svg ai_device_svg_pkey; Type: CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.ai_device_svg
    ADD CONSTRAINT ai_device_svg_pkey PRIMARY KEY (device_id);


--
-- Name: device_dashboard device_dashboard_device_id_key; Type: CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.device_dashboard
    ADD CONSTRAINT device_dashboard_device_id_key UNIQUE (device_id);


--
-- Name: device_dashboard device_dashboard_pkey; Type: CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.device_dashboard
    ADD CONSTRAINT device_dashboard_pkey PRIMARY KEY (id);


--
-- Name: device_oids device_oids_device_id_oid_template_id_key; Type: CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.device_oids
    ADD CONSTRAINT device_oids_device_id_oid_template_id_key UNIQUE (device_id, oid_template_id);


--
-- Name: device_oids device_oids_pkey; Type: CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.device_oids
    ADD CONSTRAINT device_oids_pkey PRIMARY KEY (id);


--
-- Name: device_templates device_templates_pkey; Type: CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.device_templates
    ADD CONSTRAINT device_templates_pkey PRIMARY KEY (device_id, template_id);


--
-- Name: device_thresholds device_thresholds_device_id_metric_name_key; Type: CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.device_thresholds
    ADD CONSTRAINT device_thresholds_device_id_metric_name_key UNIQUE (device_id, metric_name);


--
-- Name: device_thresholds device_thresholds_pkey; Type: CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.device_thresholds
    ADD CONSTRAINT device_thresholds_pkey PRIMARY KEY (id);


--
-- Name: device_widgets device_widgets_pkey; Type: CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.device_widgets
    ADD CONSTRAINT device_widgets_pkey PRIMARY KEY (id);


--
-- Name: discovered_oids discovered_oids_device_id_oid_key; Type: CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.discovered_oids
    ADD CONSTRAINT discovered_oids_device_id_oid_key UNIQUE (device_id, oid);


--
-- Name: discovered_oids discovered_oids_pkey; Type: CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.discovered_oids
    ADD CONSTRAINT discovered_oids_pkey PRIMARY KEY (id);


--
-- Name: discovery_results discovery_results_pkey; Type: CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.discovery_results
    ADD CONSTRAINT discovery_results_pkey PRIMARY KEY (id);


--
-- Name: home_dashboard home_dashboard_pkey; Type: CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.home_dashboard
    ADD CONSTRAINT home_dashboard_pkey PRIMARY KEY (id);


--
-- Name: interface_names interface_names_device_id_if_index_key; Type: CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.interface_names
    ADD CONSTRAINT interface_names_device_id_if_index_key UNIQUE (device_id, if_index);


--
-- Name: interface_names interface_names_pkey; Type: CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.interface_names
    ADD CONSTRAINT interface_names_pkey PRIMARY KEY (id);


--
-- Name: monitoring_templates monitoring_templates_pkey; Type: CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.monitoring_templates
    ADD CONSTRAINT monitoring_templates_pkey PRIMARY KEY (id);


--
-- Name: notification_config notification_config_pkey; Type: CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.notification_config
    ADD CONSTRAINT notification_config_pkey PRIMARY KEY (key);


--
-- Name: notification_log notification_log_pkey; Type: CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.notification_log
    ADD CONSTRAINT notification_log_pkey PRIMARY KEY (id);


--
-- Name: oid_categories oid_categories_name_key; Type: CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.oid_categories
    ADD CONSTRAINT oid_categories_name_key UNIQUE (name);


--
-- Name: oid_categories oid_categories_pkey; Type: CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.oid_categories
    ADD CONSTRAINT oid_categories_pkey PRIMARY KEY (id);


--
-- Name: oid_monitoring_whitelist oid_monitoring_whitelist_pkey; Type: CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.oid_monitoring_whitelist
    ADD CONSTRAINT oid_monitoring_whitelist_pkey PRIMARY KEY (oid_prefix);


--
-- Name: oid_templates oid_templates_pkey; Type: CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.oid_templates
    ADD CONSTRAINT oid_templates_pkey PRIMARY KEY (id);


--
-- Name: oid_value_maps oid_value_maps_pkey; Type: CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.oid_value_maps
    ADD CONSTRAINT oid_value_maps_pkey PRIMARY KEY (id);


--
-- Name: oid_value_maps oid_value_maps_vendor_metric_name_key; Type: CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.oid_value_maps
    ADD CONSTRAINT oid_value_maps_vendor_metric_name_key UNIQUE (vendor, metric_name);


--
-- Name: syslog_rule_hits syslog_rule_hits_pkey; Type: CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.syslog_rule_hits
    ADD CONSTRAINT syslog_rule_hits_pkey PRIMARY KEY (rule_id);


--
-- Name: syslog_rules syslog_rules_pkey; Type: CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.syslog_rules
    ADD CONSTRAINT syslog_rules_pkey PRIMARY KEY (id);


--
-- Name: system_settings system_settings_pkey; Type: CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.system_settings
    ADD CONSTRAINT system_settings_pkey PRIMARY KEY (key);


--
-- Name: template_dashboard template_dashboard_pkey; Type: CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.template_dashboard
    ADD CONSTRAINT template_dashboard_pkey PRIMARY KEY (template_id);


--
-- Name: template_oids template_oids_pkey; Type: CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.template_oids
    ADD CONSTRAINT template_oids_pkey PRIMARY KEY (id);


--
-- Name: topology_edges topology_edges_pkey; Type: CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.topology_edges
    ADD CONSTRAINT topology_edges_pkey PRIMARY KEY (id);


--
-- Name: topology_nodes topology_nodes_pkey; Type: CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.topology_nodes
    ADD CONSTRAINT topology_nodes_pkey PRIMARY KEY (device_id);


--
-- Name: vendor_profiles vendor_profiles_oid_prefix_key; Type: CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.vendor_profiles
    ADD CONSTRAINT vendor_profiles_oid_prefix_key UNIQUE (oid_prefix);


--
-- Name: vendor_profiles vendor_profiles_pkey; Type: CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.vendor_profiles
    ADD CONSTRAINT vendor_profiles_pkey PRIMARY KEY (id);


--
-- Name: idx_device_widgets_device; Type: INDEX; Schema: public; Owner: -
--

CREATE INDEX idx_device_widgets_device ON public.device_widgets USING btree (device_id);


--
-- Name: idx_discovery_results_device; Type: INDEX; Schema: public; Owner: -
--

CREATE INDEX idx_discovery_results_device ON public.discovery_results USING btree (device_id);


--
-- Name: idx_syslog_rules_device; Type: INDEX; Schema: public; Owner: -
--

CREATE INDEX idx_syslog_rules_device ON public.syslog_rules USING btree (device_id);


--
-- Name: idx_syslog_rules_enabled; Type: INDEX; Schema: public; Owner: -
--

CREATE INDEX idx_syslog_rules_enabled ON public.syslog_rules USING btree (enabled);


--
-- Name: idx_thresholds_device; Type: INDEX; Schema: public; Owner: -
--

CREATE INDEX idx_thresholds_device ON public.device_thresholds USING btree (device_id);


--
-- Name: oid_templates_oid_unique; Type: INDEX; Schema: public; Owner: -
--

CREATE UNIQUE INDEX oid_templates_oid_unique ON public.oid_templates USING btree (oid);


--
-- Name: ai_device_analysis ai_device_analysis_device_id_fkey; Type: FK CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.ai_device_analysis
    ADD CONSTRAINT ai_device_analysis_device_id_fkey FOREIGN KEY (device_id) REFERENCES public.devices(id) ON DELETE CASCADE;


--
-- Name: ai_device_svg ai_device_svg_device_id_fkey; Type: FK CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.ai_device_svg
    ADD CONSTRAINT ai_device_svg_device_id_fkey FOREIGN KEY (device_id) REFERENCES public.devices(id) ON DELETE CASCADE;


--
-- Name: device_dashboard device_dashboard_device_id_fkey; Type: FK CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.device_dashboard
    ADD CONSTRAINT device_dashboard_device_id_fkey FOREIGN KEY (device_id) REFERENCES public.devices(id) ON DELETE CASCADE;


--
-- Name: device_oids device_oids_device_id_fkey; Type: FK CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.device_oids
    ADD CONSTRAINT device_oids_device_id_fkey FOREIGN KEY (device_id) REFERENCES public.devices(id) ON DELETE CASCADE;


--
-- Name: device_oids device_oids_oid_template_id_fkey; Type: FK CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.device_oids
    ADD CONSTRAINT device_oids_oid_template_id_fkey FOREIGN KEY (oid_template_id) REFERENCES public.oid_templates(id) ON DELETE CASCADE;


--
-- Name: device_templates device_templates_device_id_fkey; Type: FK CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.device_templates
    ADD CONSTRAINT device_templates_device_id_fkey FOREIGN KEY (device_id) REFERENCES public.devices(id) ON DELETE CASCADE;


--
-- Name: device_templates device_templates_template_id_fkey; Type: FK CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.device_templates
    ADD CONSTRAINT device_templates_template_id_fkey FOREIGN KEY (template_id) REFERENCES public.monitoring_templates(id) ON DELETE CASCADE;


--
-- Name: device_thresholds device_thresholds_device_id_fkey; Type: FK CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.device_thresholds
    ADD CONSTRAINT device_thresholds_device_id_fkey FOREIGN KEY (device_id) REFERENCES public.devices(id) ON DELETE CASCADE;


--
-- Name: device_widgets device_widgets_device_id_fkey; Type: FK CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.device_widgets
    ADD CONSTRAINT device_widgets_device_id_fkey FOREIGN KEY (device_id) REFERENCES public.devices(id) ON DELETE CASCADE;


--
-- Name: discovered_oids discovered_oids_device_id_fkey; Type: FK CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.discovered_oids
    ADD CONSTRAINT discovered_oids_device_id_fkey FOREIGN KEY (device_id) REFERENCES public.devices(id) ON DELETE CASCADE;


--
-- Name: discovery_results discovery_results_device_id_fkey; Type: FK CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.discovery_results
    ADD CONSTRAINT discovery_results_device_id_fkey FOREIGN KEY (device_id) REFERENCES public.devices(id) ON DELETE CASCADE;


--
-- Name: interface_names interface_names_device_id_fkey; Type: FK CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.interface_names
    ADD CONSTRAINT interface_names_device_id_fkey FOREIGN KEY (device_id) REFERENCES public.devices(id) ON DELETE CASCADE;


--
-- Name: monitoring_templates monitoring_templates_created_by_fkey; Type: FK CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.monitoring_templates
    ADD CONSTRAINT monitoring_templates_created_by_fkey FOREIGN KEY (created_by) REFERENCES public.users(id);


--
-- Name: oid_templates oid_templates_category_id_fkey; Type: FK CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.oid_templates
    ADD CONSTRAINT oid_templates_category_id_fkey FOREIGN KEY (category_id) REFERENCES public.oid_categories(id);


--
-- Name: syslog_rule_hits syslog_rule_hits_rule_id_fkey; Type: FK CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.syslog_rule_hits
    ADD CONSTRAINT syslog_rule_hits_rule_id_fkey FOREIGN KEY (rule_id) REFERENCES public.syslog_rules(id) ON DELETE CASCADE;


--
-- Name: syslog_rules syslog_rules_device_id_fkey; Type: FK CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.syslog_rules
    ADD CONSTRAINT syslog_rules_device_id_fkey FOREIGN KEY (device_id) REFERENCES public.devices(id) ON DELETE CASCADE;


--
-- Name: template_dashboard template_dashboard_template_id_fkey; Type: FK CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.template_dashboard
    ADD CONSTRAINT template_dashboard_template_id_fkey FOREIGN KEY (template_id) REFERENCES public.monitoring_templates(id) ON DELETE CASCADE;


--
-- Name: template_oids template_oids_oid_template_id_fkey; Type: FK CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.template_oids
    ADD CONSTRAINT template_oids_oid_template_id_fkey FOREIGN KEY (oid_template_id) REFERENCES public.oid_templates(id) ON DELETE CASCADE;


--
-- Name: template_oids template_oids_template_id_fkey; Type: FK CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.template_oids
    ADD CONSTRAINT template_oids_template_id_fkey FOREIGN KEY (template_id) REFERENCES public.monitoring_templates(id) ON DELETE CASCADE;


--
-- Name: topology_nodes topology_nodes_device_id_fkey; Type: FK CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.topology_nodes
    ADD CONSTRAINT topology_nodes_device_id_fkey FOREIGN KEY (device_id) REFERENCES public.devices(id) ON DELETE CASCADE;


--
-- PostgreSQL database dump complete
--

\unrestrict 3wJmzxfAhJaP87Eod9u80IX20wk0Cwz2cgweQCIjhKH4v9thSgp4WQm4qECejRk

