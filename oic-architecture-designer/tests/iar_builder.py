# release-scan: allow-secret-markers
"""Builds small synthetic .iar archives for tests (no real client data)."""
import io
import zipfile

BASE = "icspackage/project/DEMO_FLOW_01.00.0000"

APPINSTANCE = """<?xml version='1.0' encoding='UTF-8'?>
<ns2:ApplicationInstance xmlns:ns2="http://xmlns.oracle.com/adapters/cloud"><id>x</id><instanceCode>{code}</instanceCode>
<displayName>{code}</displayName><applicationTypeRef>{typ}</applicationTypeRef>
<connectionProperties><connectionProperty><name>csfkey</name><value>SECRETVALUE123</value></connectionProperty>
<connectionProperty><name>WalletPassword</name><value>hunter2</value></connectionProperty></connectionProperties></ns2:ApplicationInstance>"""


def app(name, role, code, ep, mep="push-sync"):
    return f"""<application name="{name}"><role>{role}</role><adapter><type>app-adapter</type><code>{code}</code><name>{ep}</name></adapter><mep>{mep}</mep></application>"""


def mctx(name, resource, fault=None):
    f = f'<wsdlFault faultName="{fault}" namespace="urn:x"/>' if fault else ""
    return f'<messageContext name="{name}"><resourceRef refUri="{resource}"/><rootElement elementName="e" namespace="urn:x"/>{f}</messageContext>'


def project_xml(orchestration, extra_procs="", apps=None, mctxs=None, pct="100"):
    apps = apps if apps is not None else [app("application_1", "source", "SRC_CONN", "InboundEp"), app("application_2", "target", "DST_CONN", "OutboundEp")]
    mctxs = mctxs if mctxs is not None else [mctx("messagecontext_1", "application_2/in/rg/res", None), mctx("messagecontext_9", "application_2/in/rg/res", "SomeFault")]
    return f"""<?xml version="1.0" encoding="UTF-8"?>
<ns3:icsproject xmlns="http://www.oracle.com/2014/03/ics/flow/definition" xmlns:ns2="http://www.oracle.com/2014/03/ics/project/definition" xmlns:ns3="http://www.oracle.com/2014/03/ics/project" name="project_1">
<ns2:projectCode>DEMO_FLOW</ns2:projectCode><ns2:projectVersion>01.00.0000</ns2:projectVersion><ns2:projectName>DEMO_FLOW</ns2:projectName>
<ns2:percentComplete>{pct}</ns2:percentComplete><ns2:projectHasErrors>false</ns2:projectHasErrors><ns2:projectHasWarnings>false</ns2:projectHasWarnings>
<ns3:icsflow name="flow_1">{''.join(apps)}
<processor name="processor_1"><type>integrationMetadata</type></processor>
<processor name="processor_2"><type>transformer</type><output name="o"><messageContextRef refUri="messagecontext_1"/></output></processor>
<processor name="processor_3"><type>for</type><processorName>Loop1</processorName></processor>
<processor name="processor_4"><type>catch</type><resourceRef refUri="messagecontext_9"/></processor>
<processor name="processor_5"><type>catch</type></processor>
<processor name="processor_6"><type>activityStreamLogger</type><processorName>Log1</processorName></processor>
{extra_procs}
{''.join(mctxs)}
<orchestration>{orchestration}</orchestration></ns3:icsflow></ns3:icsproject>"""


DEFAULT_ORCH = """<integrationMetadata id="im0" refUri="processor_1"/>
<receive id="r0" refUri="application_1/outbound/output_1"/>
<transformer id="m0" refUri="processor_2"/>
<invoke id="i0" refUri="application_2" name="Call1"/>
<try id="t0" name="Guard"><for id="f0" refUri="processor_3"><invoke id="i1" refUri="application_2" name="Call2"/></for>
<catch id="c0" refUri="processor_4"><activityStreamLogger id="l0" refUri="processor_6"/></catch></try>
<reply id="y0" refUri="application_1/outbound/input_1"/>"""


def make_iar(path, orchestration=DEFAULT_ORCH, extra_entries=None, **kw):
    files = {
        f"{BASE}/PROJECT-INF/project.xml": project_xml(orchestration, **kw),
        f"{BASE}/ics_project_attributes.properties": "smartTags=app\\:rest,style\\:app driven orchestration\nlastUpdatedICSVersion=26.01.2-EC\n",
        "icspackage/appinstances/SRC_CONN.xml": APPINSTANCE.format(code="SRC_CONN", typ="rest"),
        "icspackage/appinstances/DST_CONN.xml": APPINSTANCE.format(code="DST_CONN", typ="ftp"),
    }
    files.update(extra_entries or {})
    with zipfile.ZipFile(path, "w", zipfile.ZIP_DEFLATED) as z:
        for n, c in files.items():
            if c is None:
                continue
            z.writestr(n, c)
    return path


def raw_zip(path, entries, deflate=True):
    """entries: list of (zipfile.ZipInfo | name, bytes)."""
    with zipfile.ZipFile(path, "w", zipfile.ZIP_DEFLATED if deflate else zipfile.ZIP_STORED) as z:
        for n, c in entries:
            z.writestr(n, c)
    return path
