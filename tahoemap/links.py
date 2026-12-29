"""links - the web addresses of the explorer (the searchable site, pipeline stage `explorer`), shared by every
surface that points into it: the vault notes, the map, the look-ups and the explorer itself.

    site = links.site_url(None)                  # the default: https://<owner>.github.io/<repo>/ of this checkout
    links.gene(site, 123, "drugs")               # https://.../#/gene/col:123/drugs   (a key: an int)
    links.gene(site, "TRIM72")                   # https://.../#/gene/TRIM72          (a label: the page resolves it)
    links.drug(site, 12)                         # https://.../#/drug/drug:12
    links.dd(site, 45, "lines")                  # https://.../#/dd/45/lines
    links.map_gene(site, 123)                    # https://.../map/gene_map.html#col=123
    links.data_path("x", 123)                    # x/00/00123.js (the path of a data file: EXPLORER_PATHS)

Where the addresses come from. The explorer is published on GitHub Pages (the `site` branch of the code's GitHub
repository) and its data volumes in repositories named <repo>-data-<k> (volume data_<k>) and <repo>-data-dd-<k>
(volume data_dd_<k>; docs/explorer-data.md), read through raw.githubusercontent.com: data_repo() names them for the
explorer stage's d/hosts.js and for export's repositories and publish scripts alike. The owner and the repository
are read from `git remote get-url origin` of the code checkout, in any of its forms: https
(https://github.com/OWNER/REPO.git), ssh (git@github.com:OWNER/REPO.git, ssh://git@github.com/OWNER/REPO), or a
local git proxy (http://proxy@127.0.0.1:PORT/git/OWNER/REPO). A site URL given by the user (--site-url) wins; '',
'none' or 'off' means there is no site.

Without a site URL (no git, no GitHub remote, or switched off) every builder returns None, and a caller says where
the explorer is on disk instead (local_hint: 'explorer: open OUT/explorer/web/index.html').

Routes take a key (an int: the keys.py index, a label-free rank) or a label (a str). A key gives the key form of R7
(col:<col>, drug:<drug_rank>, line:<line>, module:<module>; drug-doses by dd); a label is resolved by the page, which
lists every match when the label names several entities or none (CORE-137). Every route is a hash route (#/...), so
the same address works on GitHub Pages and in a folder opened from disk. Each path segment is percent-encoded with
q() (urllib.parse.quote with no safe characters). Data paths come from EXPLORER_PATHS of
tahoemap/schema_parts/explorer_data.py, the record the pages read from d/paths.js (CORE-136, LOOKUPS-EXPLORER-214).
"""

import os
import re
import urllib.parse

from .common import find_git, git_out

CONTRACT = "2.0.0"

CODE_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
GENE_TABS = ("overview", "drugs", "lines", "corr", "partners", "comparisons", "baseline", "xref", "downloads")
GENE_SUBS = ("line", "drug", "dd")
OFF = ("", "none", "off", "no", "false")
LOCAL_INDEX = "OUT/explorer/web/index.html"

# a GitHub remote: https://github.com/O/R(.git), git@github.com:O/R(.git), ssh://git@github.com(:22)/O/R(.git)
_GITHUB = re.compile(r"github\.com(?::\d+)?[:/]+([^/\s:]+)/([^/\s]+?)(?:\.git)?/*$", re.I)
# a local git proxy in front of GitHub: http(s)://user@127.0.0.1:PORT/git/O/R(.git)
_PROXY = re.compile(r"^https?://[^/\s]+/git/([^/\s]+)/([^/\s]+?)(?:\.git)?/*$", re.I)
_NAME = re.compile(r"^[A-Za-z0-9._-]+$")


def parse_remote(url):
    """(owner, repo) of a GitHub remote URL in https, ssh or local-proxy form; None for anything else."""
    url = str(url or "").strip()
    if not url:
        return None
    m = _GITHUB.search(url) or _PROXY.match(url)
    if not m:
        return None
    owner, repo = m.group(1), m.group(2)
    if not (_NAME.match(owner) and _NAME.match(repo)) or repo in (".", ".."):
        return None
    return owner, repo


def github_repo(code_root=None):
    """(owner, repo) of the code checkout's `origin` remote (git remote get-url origin), or None when there is no
    git, no origin, or it is not a GitHub repository."""
    root = code_root or CODE_ROOT
    url = git_out(find_git(), root, "remote", "get-url", "origin", timeout=20)
    return parse_remote(url)


def site_url_default(code_root=None):
    """https://<owner>.github.io/<repo>/ (GitHub Pages of the code's repository), or None."""
    r = github_repo(code_root)
    return f"https://{r[0]}.github.io/{r[1]}/" if r else None


def data_repo_suffix(volume):
    """The suffix of a data volume's repository name: '-data-<k>' for data_<k>, '-data-dd-<k>' for data_dd_<k>."""
    v = str(volume)
    if v.startswith("data_dd_"):
        return "-data-dd-" + v[len("data_dd_"):]
    if v.startswith("data_"):
        return "-data-" + v[len("data_"):]
    raise ValueError(f"not a data volume: {volume}")


def data_repo(repo, volume):
    """The repository of a data volume: <repo>-data-<k> (data_<k>), <repo>-data-dd-<k> (data_dd_<k>). The one naming
    of the stage's d/hosts.js, export's DATA_REPO and the publish scripts."""
    return f"{repo}{data_repo_suffix(volume)}"


def data_volume_url(volume, url=None, code_root=None, repo=None):
    """The base URL of a data volume: `url` (--data-url) with {volume} replaced by the volume name, normalised
    ('', 'none', 'off': None); else https://raw.githubusercontent.com/<owner>/<data_repo(repo, volume)>/main/ of the
    code's repository (`repo` = (owner, repo) when known, else github_repo(code_root)); else None."""
    if url is not None:
        return norm_url(str(url).replace("{volume}", str(volume)))
    r = repo if repo is not None else github_repo(code_root)
    return f"https://raw.githubusercontent.com/{r[0]}/{data_repo(r[1], volume)}/main/" if r else None


def data_url_default(code_root=None):
    """The base URL of the first data volume data_1 (data_volume_url), or None."""
    return data_volume_url("data_1", code_root=code_root)


def norm_url(url):
    """A base URL as the builders use it: stripped, ending in '/'; None for '', 'none', 'off' (no site)."""
    if url is None:
        return None
    u = str(url).strip()
    if u.lower() in OFF:
        return None
    return u if u.endswith("/") else u + "/"


def site_url(url=None, code_root=None):
    """The site URL a surface links to: the one given (normalised; '', 'none', 'off' = no site), else the default of
    the code checkout (site_url_default), else None."""
    if url is not None:
        return norm_url(url)
    return site_url_default(code_root)


def data_url(url=None, code_root=None):
    """The base URL given (normalised), else that of the first data volume (data_url_default), else None."""
    if url is not None:
        return norm_url(url)
    return data_url_default(code_root)


def local_hint(out=None):
    """What to do without a site URL: 'explorer: open OUT/explorer/web/index.html' (with the real folder when out
    is given)."""
    p = os.path.join(out, "explorer", "web", "index.html") if out else LOCAL_INDEX
    return f"explorer: open {p}"


def q(s):
    """One path segment, percent-encoded (urllib.parse.quote(str(s), safe=''))."""
    return urllib.parse.quote(str(s), safe="")


def _seg(x, prefix):
    """A route segment: an int key as '<prefix>:<key>' (prefix '' for a bare key), a label percent-encoded."""
    if isinstance(x, (int,)) and not isinstance(x, bool) or type(x).__name__ in ("int64", "int32"):
        return f"{prefix}:{int(x)}" if prefix else str(int(x))
    return q(x)


def gene(site, key_or_label, tab=None, sub=None):
    """A token's page: #/gene/col:<col> for an int (the key), #/gene/<label> for a str; then /<tab> (GENE_TABS) or
    a sub-page sub = ('line', line) | ('drug', drug_rank) | ('dd', dd), each a key or a label."""
    if not site:
        return None
    if tab is not None and sub is not None:
        raise ValueError("links.gene: give a tab or a sub-page, not both")
    if tab is not None and tab not in GENE_TABS:
        raise ValueError(f"links.gene: unknown tab {tab!r} (one of {', '.join(GENE_TABS)})")
    u = f"{site}#/gene/{_seg(key_or_label, 'col')}"
    if tab:
        u += "/" + tab
    if sub is not None:
        kind, value = sub
        if kind not in GENE_SUBS:
            raise ValueError(f"links.gene: unknown sub-page {kind!r} (one of {', '.join(GENE_SUBS)})")
        u += f"/{kind}/{_seg(value, '' if kind == 'dd' else kind)}"
    return u


def drug(site, drug_rank, tab=None):
    """A drug's page: #/drug/drug:<drug_rank> (or #/drug/<label>)[/<tab>]."""
    return f"{site}#/drug/{_seg(drug_rank, 'drug')}" + (f"/{tab}" if tab else "") if site else None


def dd(site, dd_, tab=None):
    """A drug-dose's page: #/dd/<dd>[/<tab>] (dd = the drug-dose key, atlas/effects/keys/dds.parquet)."""
    return f"{site}#/dd/{_seg(dd_, '')}" + (f"/{tab}" if tab else "") if site else None


def line(site, line_, tab=None):
    """A cell line's page: #/line/line:<line> (or #/line/<label>)[/<tab>]."""
    return f"{site}#/line/{_seg(line_, 'line')}" + (f"/{tab}" if tab else "") if site else None


def module(site, m):
    """A module's page: #/module/module:<m>."""
    return f"{site}#/module/{_seg(m, 'module')}" if site else None


def pair(site, a, b):
    """Two tokens side by side: #/pair/col:<a>/col:<b> (or labels)."""
    return f"{site}#/pair/{_seg(a, 'col')}/{_seg(b, 'col')}" if site else None


def browse(site, what):
    """A complete table: #/browse/<genes|drugs|drugdoses|lines|modules|plates|sets>."""
    return f"{site}#/browse/{q(what)}" if site else None


def search(site, text):
    """Every match of a search: #/search/<text>."""
    return f"{site}#/search/{q(text)}" if site else None


def files(site):
    """The 'What is where' page: #/files."""
    return f"{site}#/files" if site else None


def home(site):
    """The explorer's home page."""
    return site or None


def map_gene(site, key_or_label=None):
    """The map with a token selected: <site>map/gene_map.html#col=<col> for a key, #<label> for a label; the map
    without one."""
    if not site:
        return None
    u = f"{site}map/gene_map.html"
    if key_or_label is None or key_or_label == "":
        return u
    s = _seg(key_or_label, "col")
    return u + "#" + (s.replace(":", "=", 1) if s.startswith("col:") else s)


def vault_base(code_root=None):
    """https://github.com/<owner>/<repo>/blob/results/ (the results branch, where the export puts the vault notes),
    or None without a GitHub remote. A note's address is this base + its path ('vault/Drugs/X.md')."""
    r = github_repo(code_root)
    return f"https://github.com/{r[0]}/{r[1]}/blob/results/" if r else None


def vault_note(base, path):
    """A vault note's address: base (vault_base) + the note's path with each segment percent-encoded; None without a
    base or a path."""
    if not base or not path:
        return None
    return base + "/".join(q(p) for p in str(path).replace("\\", "/").split("/"))


def data_path(kind, key) -> str:
    """The volume-relative path of the data or meta file of a key: the EXPLORER_PATHS pattern of the kind formatted
    with the key (and the bucket b = col // 16, k = col // 4096 where the pattern names them); a name for the kinds
    t, xs, xv and meta."""
    from .schema_parts.explorer_data import EXPLORER_PATHS
    pattern, keydef, _fam = EXPLORER_PATHS["kinds"][kind]
    names = sorted(set(re.findall(r"\{([A-Za-z_][A-Za-z0-9_]*)", pattern)))
    if not names:
        return pattern
    if names == ["name"]:
        return pattern.replace("{name}", str(key))
    values = {n: int(key) for n in names}
    m = re.match(r"\s*([A-Za-z_]\w*)\s*=\s*(\w+)\s*//\s*(\d+)\s*$", str(keydef))
    if m:
        values[m.group(1)] = int(key) // int(m.group(3))
    return _format(pattern, values)


def _format(pattern, values):
    """A pattern of EXPLORER_PATHS ('{b // 100:02d}', '{col:05d}') with integer values bound."""
    def one(mm):
        expr, fmt = mm.group(1), mm.group(2) or ""
        parts = [x.strip() for x in expr.split("//")]
        v = values[parts[0]]
        for d in parts[1:]:
            v //= int(d)
        return format(v, fmt)
    return re.sub(r"\{([^:}]+)(?::([^}]*))?\}", one, pattern)


def data_gene_path(col):
    """A token's per-token file (x kind): x/NN/CCCCC.js, NN = col // 1000."""
    return data_path("x", int(col))


def data_dd_path(dd_):
    """A drug-dose's file (p kind): p/NN/DDDD.js, NN = dd // 100."""
    return data_path("p", int(dd_))
