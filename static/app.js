"use strict";
const $ = (q) => document.querySelector(q),
  dialog = $("dialog"),
  e = (v) =>
    String(v ?? "").replace(
      /[&<>"']/g,
      (k) =>
        ({
          "&": "&amp;",
          "<": "&lt;",
          ">": "&gt;",
          '"': "&quot;",
          "'": "&#39;",
        })[k],
    ),
  icon = (n) => (n ? '<i data-lucide="' + n + '"></i>' : ""),
  icons = () => lucide.createIcons(),
  btn = (a, t, n = "", cl = "", id = 0) =>
    `<button type="button" ${!t ? 'aria-label="' + e(a) + '"' : ""} class="${cl}" data-a="${a}" data-id="${id}">${icon(n)}${t}</button>`,
  tag = (t, c = "blue") => `<span class="tag ${c}">${e(t)}</span>`,
  empty = (t = "No records yet") => '<div class="empty">' + e(t) + "</div>",
  panel = (t, content, actions = "") =>
    `<section class="panel"><div class="row heading"><h2>${t}</h2>${actions}</div>${content}</section>`,
  pad = (s) => '<div class="pad">' + s + "</div>",
  item = (s) => '<div class="item">' + s + "</div>",
  unique = (a) => [...new Set(a)],
  options = (a, v) =>
    a
      .map((s) => `<option ${s === v ? "selected" : ""}>${e(s)}</option>`)
      .join(""),
  date = (s) =>
    s
      ? new Date(s.slice(0, 10) + "T00:00").toLocaleDateString("en-GB", {
          day: "numeric",
          month: "short",
        })
      : "Unknown",
  stamp = (s) => date(s) + " · " + s.slice(11, 16),
  pct = (n, d) => (d ? Math.round((n / d) * 100) + "%" : "—"),
  sum = (a) => a.reduce((s, v) => s + v, 0);
const names = [
    "Command Centre",
    "Opportunity Radar",
    "Employer Intelligence",
    "Stakeholder Intelligence",
    "Cohort Intelligence",
    "Outreach Studio",
    "Approval Queue",
    "Conversations",
    "Meetings",
    "Analytics",
    "Agent Activity",
    "Settings",
    "Market Scanner",
    "Job Intelligence",
    "Startup Intelligence",
    "GCC Intelligence",
    "Exports",
    "Integrations",
  ],
  symbols = [
    "layout-dashboard",
    "radar",
    "building-2",
    "contact-round",
    "graduation-cap",
    "layers",
    "send",
    "messages-square",
    "calendar-days",
    "chart-no-axes-combined",
    "activity",
    "settings-2",
    "scan-line",
    "briefcase-business",
    "rocket",
    "globe",
    "download",
    "plug",
  ],
  positive = [
    "Interested",
    "Meeting requested",
    "Information requested",
    "Internship opportunity",
    "Project opportunity",
  ],
  colors = ["#3c66f2", "#0cab89", "#8b5ce4", "#f29736"];
let S,
  C,
  X,
  D,
  R,
  M,
  Q,
  P,
  V,
  page = 0,
  days = 30,
  funnel = false,
  filters = {},
  timer;
const company = (id) => X.find((x) => x.id === id),
  related = (arr, x) => arr.filter((y) => y.company === x.id),
  qualified = (x) =>
    x.eligible && x.score >= 70 && x.current && x.coverage >= 60,
  delivered = (D) =>
    D.filter((d) => ["Delivered", "Submitted"].includes(d.state)),
  recent = (s, n = days) => s.slice(0, 10) >= ago(n - 1),
  ago = (n) =>
    new Date(Date.parse(S.today.slice(0, 10)) - 864e5 * n)
      .toISOString()
      .slice(0, 10);
async function api(action = "", id = 0, data = {}) {
  const r = await fetch(
    "/api" + (action ? "/" + action : ""),
    action
      ? {
          method: "POST",
          headers: { "Content-Type": "application/json", "X-Covalent": "1" },
          body: JSON.stringify({ id, data }),
        }
      : {},
  );
  const j = await r.json();
  if (!r.ok)
    throw Error(typeof j.detail === "string" ? j.detail : "Invalid request");
  return j;
}
function toast(t) {
  let a = $("#toast");
  (dialog.open ? dialog : document.body).append(a);
  a.textContent = t;
  a.style.display = "block";
  clearTimeout(timer);
  timer = setTimeout(() => (a.style.display = "none"), 3800);
}
async function load() {
  S = await api();
  C = S.cfg;
  X = S.companies;
  D = S.drafts;
  R = S.responses;
  M = S.meetings;
  Q = D.filter((d) => d.state === "Review");
  P = R.filter((r) => positive.includes(r.category));
  V = X.filter((x) => x.checked && !x.blocked);
}
function go(i, filter = {}) {
  dialog.close();
  page = i;
  filters = filter;
  if (innerWidth <= 1020) document.body.classList.remove("collapsed");
  render();
  scrollTo(0, 0);
}
function render() {
  document.title = names[page] + " · Covalent";
  $("aside").innerHTML =
    `<div class="brand" data-a="nav"><svg viewBox="0 0 36 36" fill="none" stroke="#365fea" stroke-width="5" stroke-linecap="round"><path d="M29 10A14 14 0 1 0 29 26M23 14a6.5 6.5 0 1 0 0 8"/><path d="M20 18H33"/></svg>COVALENT</div>
 <button class="org" data-a="nav" data-id="4"><span class="mu avatar">MU</span><span>${e(C.institution)}<br><small>Corporate Relations</small></span><span class="end">${icon("chevrons-up-down")}</span></button>
 <nav>${[0, 12, 13, 2, 1, 14, 15, 3, 4, 5, 6, 7, 8, 9, 16, 17, 10]
   .map(
     (i) =>
       ([0, 5, 9].includes(i)
         ? "<label>" +
           { 0: "Workspace", 5: "Engagement", 9: "Insights" }[i] +
           "</label>"
         : "") +
       btn(
         "nav",
         names[i] +
           (i === 6 && Q.length
             ? '<span class="count">' + Q.length + "</span>"
             : ""),
         symbols[i],
         page === i ? "active" : "",
         i,
       ),
   )
   .join("")}</nav>
 <div class="bottom"><nav>${btn("nav", "Settings", "settings", page === 11 ? "active" : "", 11)}</nav><div class="profile flex"><span class="avatar">${e(
   S.user
     .split(" ")
     .map((a) => a[0])
     .join("")
     .slice(0, 2),
 )}</span><div><b>${e(S.user)}</b><br><small>${S.access === "admin" ? "Administrator" : e(S.access)}</small></div></div></div>`;
  $("header").innerHTML =
    btn("sidebar", "", "panel-left", "ghost muted") +
    '<span class="hide muted">Workspace</span><span class="hide muted">' +
    icon("chevron-right") +
    "</span><b>" +
    names[page] +
    '</b><div class="end"></div>' +
    btn(
      "search",
      '<span class="hide">Search...</span><kbd>Ctrl K</kbd>',
      "search",
      "search",
    ) +
    tag(
      S.demo
        ? "Synthetic demo"
        : S.office?.mode === "approved"
          ? "Live workspace"
          : "Research mode",
      "orange",
    ) +
    btn("notifications", "", "bell", "bell ghost");
  const actions = [
    period() +
      (S.preview
        ? btn("market", "Live research", "radio", "primary")
        : btn("nav", "Market scanner", "scan-line", "primary", 12)),
    (S.preview ? btn("market", "Live research", "radio") : "") +
      btn(
        "discover",
        S.demo ? "Simulate discovery" : "Market scanner",
        "scan-line",
        "primary",
      ),
    btn("company", "Add company", "plus", "primary"),
    "",
    btn("student", "Add profile", "user-plus", "primary"),
    btn("campaign", "New campaign", "plus", "primary"),
    btn("nav", "Find employer", "plus", "primary", 2),
    btn("nav", "Record reply", "plus", "", 2),
    "",
    btn("pilot", "Evaluate pilot", "clipboard-list"),
    btn("refresh", "Refresh", "refresh-cw"),
    btn(
      "pause",
      C.paused ? "Resume sending" : "Pause all sending",
      C.paused ? "play" : "pause",
      "danger",
    ),
    btn("nav", "Integrations", "plug", "", 17),
    btn("nav", "Scan market", "scan-line", "primary", 12),
    "",
    "",
    "",
    "",
  ];
  const sub = [
    S.preview
      ? "Synthetic data only. Changes can reset. Never enter personal information."
      : "Your recruitment pipeline and priority actions at a glance.",
    "Track confirmed hiring and inferred opportunities.",
    "Review employer evidence, fit and relationship history.",
    "Professional contacts and verification status.",
    e(C.institution) + " · " + e(C.program),
    "Manage engagement by recruitment objective.",
    "Review evidence and approve individual messages.",
    "Review original responses and decide what happens next.",
    "All times in India Standard Time · 30 minutes per meeting.",
    "Conversion, targeting and capability demand across all records.",
    "Execution history and audit trail.",
    "Manage your institutional workspace.",
    "Plan source checks and inspect every attempt.",
    "Review distinct vacancies, evidence and cohort fit.",
    "India-based YC companies and portfolio watchlists.",
    "Global capability centres and corroborated expansion signals.",
    "Download the current workspace or the last filtered view.",
    "Review source coverage, provider access and communication controls.",
  ];
  $("article").innerHTML =
    `<div class="row title"><div><h1>${names[page]}</h1><p>${sub[page]}</p></div><div class="flex">${actions[page]}</div></div><div class="grid">${C.paused ? '<div class="notice">All sending paused</div>' : ""}${page === 0 ? pulse() : ""}${[dashboard, listing, listing, listing, cohort, campaigns, queue, replies, meetings, analytics, activity, settings, scanView, jobsView, startups, gccView, exportView, providerView][page]()}</div>`;
  icons();
}
function period() {
  return (
    '<select aria-label="Date range" id="period">' +
    [7, 14, 30]
      .map(
        (n) =>
          '<option value="' +
          n +
          '" ' +
          (days === n ? "selected" : "") +
          ">Last " +
          n +
          " days</option>",
      )
      .join("") +
    "</select>"
  );
}
function path(a, max) {
  const p = a.map((v, i) => [
    (i * 600) / (a.length - 1),
    180 - (178 * v) / max,
  ]);
  return (
    "M" +
    p[0] +
    p
      .slice(1)
      .map(([x, y], i) => {
        let [u, v] = p[i],
          m = (u + x) / 2;
        return " C" + m + " " + v + " " + m + " " + y + " " + x + " " + y;
      })
      .join("")
  );
}
function graph(series, id, max, grid = false) {
  return `<svg class="${grid ? "" : "spark"}" viewBox="0 0 600 180" preserveAspectRatio="none">${grid ? [0, 45, 90, 135, 180].map((y) => '<path d="M0 ' + y + 'H600" stroke="#e7ebf2" stroke-dasharray="4 4"/>').join("") : ""}${series
    .map(([a, color], i) => {
      let d = path(a, max),
        key = "g" + id + i;
      return `<defs><linearGradient id="${key}" x1="0" x2="0" y1="0" y2="1"><stop stop-color="${color}" stop-opacity=".20"/><stop offset="1" stop-color="${color}" stop-opacity=".01"/></linearGradient></defs><path d="${d} L600 180H0Z" fill="url(#${key})"/><path d="${d}" stroke="${color}" vector-effect="non-scaling-stroke" stroke-width="${grid ? 2.6 : 1.9}" fill="none" stroke-linecap="round"/>`;
    })
    .join("")}</svg>`;
}
function trend(a, n = days, window = 4) {
  return Array.from(
    { length: n },
    (_, i) =>
      a.filter(
        (t) =>
          t.slice(0, 10) <= ago(n - 1 - i) &&
          t.slice(0, 10) > ago(n - 1 - i + window),
      ).length,
  );
}
function chart() {
  let a = trend(X.map((x) => x.retrieved)),
    b = trend(X.filter(qualified).map((x) => x.retrieved)),
    max = Math.max(4, Math.ceil(Math.max(...a) / 4) * 4);
  return `<div class="flex legend"><span><i class="dot blue"></i>Discovered</span><span><i class="dot green"></i>Qualified</span><small class="end hide">4-day rolling totals</small></div><div class="chart"><div class="plot">${graph(
    [
      [a, colors[0]],
      [b, colors[1]],
    ],
    5,
    max,
    true,
  )}${[0, 1, 2, 3, 4].map((i) => '<span class="tick" style="top:' + i * 25 + '%">' + ((4 - i) * max) / 4 + "</span>").join("")}${a.map((v, i) => `<div class="hit" title="${date(ago(days - i - 1))} · ${v} discovered · ${b[i]} qualified" style="left:${(i * 100) / days}%;width:${100 / days}%"></div>`).join("")}</div><div class="axis">${Array.from({ length: 6 }, (_, i) => "<span>" + date(ago(Math.round(((days - 1) * (5 - i)) / 5))) + "</span>").join("")}</div></div>`;
}
function dashboard() {
  const stats = [
    ["Opportunities", "radar", X.map((x) => x.retrieved), 1],
    ["Verified contacts", "badge-check", V.map((x) => x.checked), 3],
    ["Positive replies", "messages-square", P.map((x) => x.received), 7],
    [
      "Meetings booked",
      "calendar-check",
      (
        S.bookings ||
        S.events.filter(
          (y) => y.action === "Meeting scheduled" || y.action === "book",
        )
      ).map((y) => y.stamp),
      8,
    ],
  ];
  const cards = stats
    .map(([label, n, arr, to], i) => {
      let a = trend(arr, 14, 3),
        v = arr.filter((t) => recent(t)).length,
        w = arr.filter((t) => recent(t, days * 2) && !recent(t)).length;
      return `<section class="panel metric" data-a="stat" data-id="${to}"><div class="flex"><span class="icon" style="color:${colors[i]}">${icon(n)}</span>${label}</div><strong>${v}</strong><small class="muted">${arr.filter((t) => recent(t, Math.min(7, days))).length} in last 7 days</small>${graph([[a, colors[i]]], i, Math.max(...a, 1))}</section>`;
    })
    .join("");
  const actions = [
    [
      "Outreach approvals",
      "Review pending drafts",
      "send",
      "blue",
      Q.length,
      6,
    ],
    [
      "Interested employers",
      "Coordinate a meeting",
      "message-circle",
      "green",
      waiting().length,
      7,
    ],
    [
      "Contact verification",
      "Check business channels",
      "user-round-check",
      "orange",
      X.filter((x) => !x.checked).length,
      3,
    ],
    [
      "Upcoming meetings",
      "Prepare meeting briefs",
      "calendar-clock",
      "purple",
      upcoming().length,
      8,
    ],
  ];
  return (
    '<div class="metrics">' +
    cards +
    '</div><div class="split">' +
    panel(
      "Opportunity trends",
      funnel ? pad(pipeline()) : chart(),
      '<div class="flex tabs">' +
        btn("trend", "Trend", "", funnel ? "" : "selected") +
        btn("funnel", "Funnel", "", funnel ? "selected" : "") +
        "</div>",
    ) +
    '<section class="panel actions"><div class="heading row"><h2>Needs attention</h2>' +
    icon("list-checks") +
    "</div>" +
    actions
      .map(
        ([t, s, n, k, v, to]) =>
          `<button class="action" data-a="task" data-id="${to}"><span class="icon ${k}">${icon(n)}</span><span>${t}<small>${s}</small></span><b class="end">${v}</b>${icon("chevron-right")}</button>`,
      )
      .join("") +
    "</section></div>" +
    panel(
      "Priority employers " + tag(X.filter(qualified).length),
      table(X.filter(qualified).slice(0, 5)),
      btn("priority", "View all " + icon("arrow-right"), "", "link"),
    ) +
    '<div class="pair">' +
    panel("Upcoming meetings", pad(meetingRows(upcoming().slice(0, 4)))) +
    panel("Recent agent activity", pad(logs(S.events.slice(0, 4)))) +
    "</div>" +
    panel(
      "Recruitment funnel",
      pad(
        pipeline() +
          "<p>" +
          delivered(D).length +
          (S.demo ? " emails delivered · " : " emails submitted · ") +
          waiting().length +
          " active discussions awaiting coordination</p>",
      ),
    )
  );
}
function waiting() {
  return P.filter(
    (r) =>
      !M.some((m) => m.company === r.company) &&
      related(R, company(r.company)).at(-1) === r,
  );
}
function upcoming() {
  return M.filter((m) => m.slot > S.today && m.outcome === "Scheduled").sort(
    (a, b) => a.slot.localeCompare(b.slot),
  );
}
function logo(x) {
  return (
    '<span class="logo" style="background:' +
    ["#191f32", "#5b42e8", "#14867e", "#ec6c36", "#3065e5", "#191c22"][
      x.id % 6
    ] +
    '">' +
    icon(
      ["hexagon", "asterisk", "orbit", "triangle", "sun", "layers"][x.id % 6],
    ) +
    "</span>"
  );
}
function score(x) {
  return (
    '<span class="flex score" title="Evidence coverage ' +
    x.coverage +
    '%">' +
    x.score +
    '<span class="track"><i style="width:' +
    x.score +
    '%"></i></span></span>'
  );
}
function table(xs) {
  let people = page === 3;
  return xs.length
    ? `<div class="scroll"><table><thead><tr>${(people ? ["Stakeholder", "Employer", "Business channel", "Verification", "Last checked"] : ["Company", "Hiring signal", "Location", "Fit score", "Status"]).map((s) => "<th>" + s + "</th>").join("")}<th></th></tr></thead><tbody>${xs
        .map((x) => {
          let d = related(D, x).at(-1),
            state = related(M, x).length
              ? "Meeting"
              : related(R, x).length
                ? "Responded"
                : d?.state || "New";
          return `<tr data-a="open" data-id="${x.id}">${people ? "<td><b>" + e(x.person || "No contact") + "</b><small>" + e(x.title) + "</small></td><td>" + e(x.name) + "</td><td>" + e(x.email || "Official website") + "</td><td>" + tag(x.blocked ? "Restricted" : x.checked ? "Verified" : "Unverified", x.blocked || !x.checked ? "orange" : "green") + "</td><td>" + date(x.checked) + "</td>" : `<td><div class="flex">${logo(x)}<div><b>${e(x.name)}</b><small>${e(x.industry)} · ${x.openCount} open · ${x.employerScore}/100</small></div></div></td><td><div class="flex">${icon(x.explicit ? "briefcase-business" : "radio")}${e(x.kind)}</div>${page === 1 ? "<small>" + (x.explicit ? "Confirmed" : "Inferred") + " · " + x.confidence + "% · " + date(x.published) + "</small>" : ""}</td><td>${e(x.city)}</td><td>${score(x)}</td><td>${tag(state, state === "Meeting" ? "purple" : state === "Responded" ? "green" : state === "Review" ? "orange" : "blue")}</td>`}<td>${icon("chevron-right")}</td></tr>`;
        })
        .join("")}</tbody></table></div>`
    : empty("No matching employers");
}
function listing() {
  let keys =
    page === 1
      ? ["industry", "kind", "city", "segment", "role", "years"]
      : ["industry", "segment"];
  return (
    '<div class="tools"><input id="query" placeholder="Search employers, roles, people" value="' +
    e(filters.query) +
    '">' +
    keys
      .map(
        (k) =>
          '<select data-filter="' +
          k +
          '"><option value="">All ' +
          k +
          "</option>" +
          options(
            unique(X.map((x) => String(x[k] ?? "Unknown"))).sort(),
            filters[k],
          ) +
          "</select>",
      )
      .join("") +
    '<select data-filter="mode"><option value="">All records</option>' +
    options(
      [
        "Qualified",
        "Inferred",
        "Confirmed",
        "Verified",
        "Unverified",
        "Recent",
        "Recent verified",
      ],
      filters.mode,
    ) +
    "</select>" +
    (page === 1
      ? ["score", "confidence"]
          .map(
            (k) =>
              '<input type="number" data-filter="' +
              k +
              '" placeholder="Minimum ' +
              k +
              '" value="' +
              e(filters[k]) +
              '">',
          )
          .join("") +
        '<input type="date" data-filter="since" title="Retrieved since" value="' +
        e(filters.since) +
        '">'
      : "") +
    btn("reset", "Reset", "rotate-ccw") +
    '</div><div class="panel" id="results">' +
    results() +
    "</div>"
  );
}
function results() {
  let xs = X.filter((x) =>
    Object.entries(filters).every(
      ([k, v]) =>
        !v ||
        (k === "query"
          ? [x.name, x.role, x.person, x.title, x.email]
              .join(" ")
              .toLowerCase()
              .includes(v.toLowerCase())
          : k === "mode"
            ? {
                Qualified: qualified(x),
                Inferred: !x.explicit,
                Confirmed: x.explicit && x.current,
                Verified: V.includes(x),
                Unverified: !x.checked,
                Recent: recent(x.retrieved),
                "Recent verified": V.includes(x) && recent(x.checked),
              }[v]
            : k === "since"
              ? x.retrieved >= v
              : ["score", "confidence"].includes(k)
                ? x[k] >= +v
                : String(x[k] ?? "Unknown") === v),
    ),
  );
  if (page === 2 || page === 3) lastFilter = { companies: xs.map((x) => x.id) };
  return (
    '<div class="heading flex"><h2>' +
    xs.length +
    " employers</h2>" +
    (page === 1
      ? btn("hidden", "Hidden Opportunity Radar", "radar", "link end")
      : "") +
    "</div>" +
    table(xs)
  );
}
function show(title, html, small = false) {
  document.body.append($("#toast"));
  $("#toast").style.display = "none";
  dialog.className = small ? "small" : "";
  dialog.innerHTML =
    '<div class="heading row"><h2>' +
    title +
    "</h2>" +
    btn("close", "", "x", "ghost") +
    "</div>" +
    pad(html);
  if (!dialog.open) dialog.showModal();
  dialog.scrollTop = 0;
  icons();
}
const field = (k, l, v = "", type = "text", optional = false) =>
  `<label class="${["textarea", "checkbox"].includes(type) ? "full" : ""}">${l}${Array.isArray(type) ? '<select name="' + k + '">' + options(type, v) + "</select>" : type === "textarea" ? '<textarea name="' + k + '" ' + (optional ? "" : "required") + ">" + e(v) + "</textarea>" : '<input name="' + k + '" type="' + type + '" ' + (type === "checkbox" ? (v ? "checked" : "") : 'value="' + e(v) + '"') + (optional ? "" : " required") + ">"}</label>`;
const form = (action, i, html, label = "Save") =>
  `<form data-form="${action}" data-id="${i}"><div class="fields">${html}</div><button class="primary">${label}</button></form>`;
function source(x, ref = x.source) {
  return S.demo
    ? "<small>Illustrative source · " + e(ref) + "</small>"
    : '<a href="' +
        e(ref) +
        '" target="_blank" rel="noopener noreferrer">' +
        e(ref) +
        "</a>";
}
function evidence(x) {
  return `<div class="stack"><div class="flex wrap">${tag(!x.current ? "Expired" : x.explicit ? "Confirmed demand" : "Inferred demand", x.current && x.explicit ? "green" : "orange")}${tag(x.confidence + "% confidence")}${score(x)}</div><div class="quote">${e(x.evidence)}</div>${source(x)}${(
    S.evidence || []
  )
    .filter(
      (y) =>
        y.company === x.id && y.source !== x.source && y.kind !== "Open roles",
    )
    .map((y) =>
      item(
        tag(y.kind) +
          (y.kind === "Open roles" ? " · Listing" : " · Inferred") +
          " · " +
          date(y.stamp) +
          "<p>" +
          e(y.evidence) +
          "</p>" +
          source(y),
      ),
    )
    .join(
      "",
    )}<p>Published ${date(x.published)} · Retrieved ${date(x.retrieved)} · Expires ${date(x.expires)}</p><h3>${e(x.name)} · ${e(x.segment)}</h3><p>${e(x.context || "Insufficient evidence")}</p><h3>${x.explicit ? "Role" : "Potential role"} · ${e(x.role)}</h3><p>${e(x.city)} · ${x.years == null ? "Experience unknown" : x.years + " years"} · ${x.salary == null ? "Compensation unknown" : "₹" + x.salary + " LPA"}</p><h3>Proposition · ${e(x.format)}</h3><p>${x.fits.length ? "Assess " + e(x.fits.join(", ")) + " through a work sample for the " + e(x.role) + " team." : "Insufficient evidence of matching capabilities. Clarify requirements first."} ${x.explicit ? "Confirm role scope and hiring timeline." : "Verify hiring plans with the relevant team before proposing recruitment."}</p><p>Project evidence · ${e(x.projects.join(", ") || "Insufficient evidence")}<br>Skill gaps · ${e(x.gaps.join(", ") || (x.skills.length ? "None identified" : "Unknown"))}</p><h3>Engagement strategy</h3><p>${!x.current ? "Refresh the evidence before outreach." : x.blocked ? "Respect contact restrictions." : related(R, x).length ? "Ask the relationship owner to review the latest response." : !x.checked ? "Verify a business channel first." : x.explicit ? "Discuss the role while the hiring signal is current." : "Start with a discovery call to validate demand."} ${!x.eligible ? "The role may require more experience than the cohort offers." : x.gaps.length ? "Clarify whether the missing skills are essential." : "Validate portfolio depth and start dates."}</p><h3>Stakeholder</h3><p>${e(x.person || "Use the official website")} · ${e(x.title || (x.segment === "High-growth" ? "Founder or hiring manager" : "University relations"))}<br>${e(x.email)} · ${x.checked ? "Verified " + date(x.checked) : "Unverified"}</p>${source(x, x.reference || x.website)}${x.blocked || !x.checked || !x.current ? '<div class="notice">Approval blocked. Check verification, restrictions and source dates. ' + e(x.restriction) + "</div>" : ""}</div>`;
}
function history(x) {
  return (
    "<h3>Relationship history</h3>" +
    related(D, x)
      .map((d) =>
        item(
          "<details><summary>" +
            e(d.state) +
            " · " +
            e(d.subject) +
            '</summary><p class="text">' +
            e(d.body) +
            "</p></details>",
        ),
      )
      .join("") +
    related(R, x)
      .map((r) =>
        item(tag(r.category) + '<p class="text">' + e(r.original) + "</p>"),
      )
      .join("") +
    meetingRows(related(M, x)) +
    logs(related(S.events, x).slice(0, 10))
  );
}
function openCompany(i) {
  let x = company(i),
    pending = related(D, x).find((d) =>
      ["Approved", "Review", "Scheduled", "Failed"].includes(d.state),
    ),
    hasReply = related(R, x).length;
  let why = [
    x.current ? x.kind + " · " + x.confidence + "% confidence" : "Expired",
    x.fits.length + " of " + x.skills.length + " skills",
    x.years == null ? "Unknown" : x.years + " yrs, max " + C.years,
    x.salary == null ? "Unknown" : "₹" + x.salary + " LPA",
    x.expansion ? "Expansion evidence" : "No expansion evidence",
    (x.geo ? "Location fits" : "Outside geography") +
      " · " +
      (x.target ? "Target role" : "Other role"),
    x.checked && !x.blocked ? "Verified" : "Unavailable",
  ];
  show(
    e(x.name) + " · Employer intelligence",
    `<div class="pair"><div>${evidence(x)}${dossier(x)}<div class="flex wrap item">${btn("contact", "Edit contact", "contact", "", i)}${btn("reply", "Record reply", "reply", "", i)}</div>${pending ? btn("review", "Review draft", "send", "primary", pending.id) : form("draft", i, field("kind", "Message type", "", hasReply ? ["Acknowledgement", "Information request", "Referral", "Meeting confirmation", "Post-meeting"] : delivered(related(D, x)).length ? ["Follow-up"] : ["Initial outreach"]), "Generate draft")}</div><div><h3>Opportunity score · ${x.score}/100</h3><p>${x.coverage}% of weighted evidence available. Unknown dimensions are excluded.</p>${S.dims.map((d, j) => item('<div class="row"><b>' + d + "</b>" + tag(x.points[j] == null ? "Unknown" : x.points[j] + " / " + C.weights[j]) + "</div><small>" + e(why[j]) + "</small>")).join("")}${form("assign", i, field("owner", "Relationship owner", x.owner), "Assign")}<br>${history(x)}${form("note", i, field("note", "Relationship notes, preferences or follow-up date", "", "textarea"), "Add note")}</div></div>`,
  );
}
function queue() {
  let list = D.filter((d) => !filters.state || filters.state === d.state);
  return (
    '<div class="tools"><select id="state"><option value="">All messages</option>' +
    options(unique(D.map((d) => d.state)), filters.state) +
    "</select></div>" +
    panel(
      "Messages " + tag(list.length),
      list
        .sort(
          (a, b) =>
            (b.state === "Review") - (a.state === "Review") || b.id - a.id,
        )
        .map((d) => {
          let x = company(d.company);
          return `<button class="action" data-a="review" data-id="${d.id}">${logo(x)}<span><b>${e(x.name)}</b> · ${e(d.kind)}<small>${e(d.subject)} · ${e(d.owner)} · ${e(d.campaign)} ${e(d.due)}</small></span><span class="end">${tag(d.state, d.state === "Review" ? "orange" : "green")}</span>${icon("chevron-right")}</button>`;
        })
        .join("") || empty(),
    )
  );
}
function review(i) {
  let d = D.find((d) => d.id === i),
    x = company(d.company),
    active = ["Review", "Approved", "Failed", "Scheduled"].includes(d.state);
  show(
    "Outreach review · " + e(x.name),
    '<div class="pair"><div>' +
      evidence(x) +
      "<br>" +
      history(x) +
      '</div><div class="stack">' +
      tag(d.state) +
      "<p>To " +
      e(d.recipient) +
      " · " +
      e(d.kind) +
      "</p>" +
      (active
        ? form(
            "edit",
            i,
            field("subject", "Subject", d.subject) +
              field("owner", "Owner", d.owner) +
              field("campaign", "Campaign", d.campaign, C.campaigns) +
              field("body", "Message", d.body, "textarea"),
            "Save changes",
          ) +
          '<div class="flex wrap">' +
          btn("regenerate", "Regenerate", "refresh-cw", "", i) +
          btn("research", "Request research", "", "", i) +
          btn("reject", "Reject", "", "danger", i) +
          "</div>" +
          (d.state === "Approved"
            ? S.demo || S.office?.mode === "approved"
              ? btn(
                  "send",
                  S.demo ? "Simulate delivery" : "Send approved email",
                  "send",
                  "primary",
                  i,
                ) +
                form(
                  "schedule",
                  i,
                  field("due", "Schedule in IST", "", "datetime-local"),
                  S.demo ? "Schedule simulation" : "Schedule approved email",
                )
              : "Live sending disabled"
            : d.state === "Scheduled"
              ? "Scheduled · " + e(d.due)
              : d.state === "Failed"
                ? "Delivery failed. Save to return to review."
                : btn("approve", "Approve saved draft", "check", "primary", i))
        : "<h3>" +
          e(d.subject) +
          '</h3><p class="text">' +
          e(d.body) +
          "</p>") +
      "</div></div>",
  );
}
function replies() {
  let list = filters.wait
    ? waiting()
    : filters.positive
      ? P.filter((r) => recent(r.received))
      : R;
  return (
    btn("reset", "Show all replies", "messages-square") +
    ([...list]
      .reverse()
      .map((r) => {
        let x = company(r.company),
          yes = waiting().includes(r);
        return panel(
          e(x.name) + " · " + e(x.person),
          pad(
            '<div class="pair"><div class="text">' +
              e(r.original) +
              "</div><div>" +
              tag(r.category, yes ? "green" : "orange") +
              "<p>" +
              (yes
                ? "Notify " + e(x.owner) + " and agree a time."
                : x.blocked
                  ? "Suppressed. No further outreach."
                  : "Review manually. Automated follow-ups stopped.") +
              '</p><div class="flex wrap">' +
              btn("open", "View history", "", "", x.id) +
              (yes
                ? btn(
                    "book",
                    "Coordinate meeting",
                    "calendar-days",
                    "primary",
                    x.id,
                  )
                : "") +
              "</div></div></div>",
          ),
          "<small>" + stamp(r.received) + "</small>",
        );
      })
      .join("") || empty())
  );
}
function meetingRows(ms) {
  return (
    ms
      .map((m) =>
        item(
          '<div class="row wrap"><div><b>' +
            e(company(m.company).name) +
            "</b><br><small>" +
            stamp(m.slot) +
            " IST · " +
            e(m.outcome) +
            "</small></div>" +
            btn("brief", "Meeting brief", "file-text", "", m.id) +
            "</div>",
        ),
      )
      .join("") || "<small>No meetings</small>"
  );
}
function meetings() {
  return (
    panel("Upcoming · " + upcoming().length, pad(meetingRows(upcoming()))) +
    panel(
      "History",
      pad(meetingRows(M.filter((m) => !upcoming().includes(m)))),
    ) +
    btn("task", "Coordinate from interested replies", "calendar-plus", "", 7)
  );
}
function campaigns() {
  return (
    '<div class="pair">' +
    C.campaigns
      .map((n, i) => {
        let a = D.filter((d) => d.campaign === n);
        return panel(
          e(n),
          pad(
            "<p>" +
              a.length +
              " messages · " +
              delivered(a).length +
              (S.demo ? " delivered · " : " submitted · ") +
              a.filter((d) => d.state === "Review").length +
              " pending</p>" +
              btn(
                "hold",
                C.hold.includes(n) ? "Resume campaign" : "Pause campaign",
                "power",
                "",
                i,
              ),
          ),
        );
      })
      .join("") +
    "</div>"
  );
}
function bars(obj, max = Math.max(1, ...Object.values(obj)), suffix = "") {
  return (
    Object.entries(obj)
      .map(
        ([k, v]) =>
          '<div class="row"><span>' +
          e(k) +
          "</span><b>" +
          v +
          suffix +
          '</b></div><div class="bar"><i style="width:' +
          Math.min(100, (v * 100) / max) +
          '%"></i></div>',
      )
      .join("") || empty()
  );
}
function pipeline() {
  let counts = [
    X.length,
    X.filter(qualified).length,
    X.filter((x) => x.context && qualified(x)).length,
    unique(
      D.filter((d) =>
        ["Scheduled", "Approved", "Delivered", "Submitted"].includes(d.state),
      ).map((d) => d.company),
    ).length,
    unique(delivered(D).map((d) => d.company)).length,
    unique(R.map((r) => r.company)).length,
    unique(M.map((m) => m.company)).length,
    unique(
      M.filter((m) => m.outcome === "Recruitment opportunity").map(
        (m) => m.company,
      ),
    ).length,
  ];
  return bars(
    Object.fromEntries(
      [
        "Discovered",
        "Qualified",
        "Researched",
        "Approved",
        "Contacted",
        "Responded",
        "Meeting",
        "Recruitment opportunity",
      ].map((k, i) => [k + " · " + pct(counts[i], X.length), counts[i]]),
    ),
    X.length || 1,
  );
}
function analytics() {
  let sent = X.filter((x) => delivered(related(D, x)).length),
    groups = (xs, k) =>
      Object.fromEntries(
        unique(xs.map((x) => x[k])).map((v) => [
          v,
          xs.filter((x) => x[k] === v).length,
        ]),
      ),
    rate = (k, records) =>
      Object.fromEntries(
        unique(sent.map((x) => x[k])).map((v) => {
          let a = sent.filter((x) => x[k] === v);
          return [
            v + " (" + a.length + ")",
            Math.round(
              (100 * a.filter((x) => related(records, x).length).length) /
                a.length,
            ),
          ];
        }),
      );
  let gaps = groups(
    X.flatMap((x) => x.gaps.map((skill) => ({ skill }))),
    "skill",
  );
  return (
    '<div class="pair">' +
    [
      ["Funnel · share of all employers", pipeline()],
      ["Responses by industry", bars(rate("industry", R), 100, "%")],
      ["Meetings by portfolio", bars(rate("segment", M), 100, "%")],
      ["Positive replies by signal", bars(rate("kind", P), 100, "%")],
      ["Opportunity geography", bars(groups(X, "city"))],
      [
        "Capability demand",
        bars(
          groups(
            X.flatMap((x) => x.skills.map((skill) => ({ skill }))),
            "skill",
          ),
        ),
      ],
      ["Outreach performance", bars(groups(D, "state"))],
      ["Employer feedback", bars(groups(R, "category"))],
      ["Positive replies by stakeholder", bars(rate("title", P), 100, "%")],
      ["Positive replies by proposition", bars(rate("format", P), 100, "%")],
    ]
      .map(([t, h]) => panel(t, pad(h)))
      .join("") +
    "</div>" +
    panel(
      "Learning recommendations",
      pad(
        "Review project evidence for " +
          e(
            Object.keys(gaps)
              .sort((a, b) => gaps[b] - gaps[a])
              .slice(0, 3)
              .join(", ") || "unverified skills",
          ) +
          ". Check the number of contacted employers in parentheses before changing targeting. Weights require manual approval.",
      ),
    )
  );
}
function logs(list) {
  return list
    .map((y) =>
      item(
        '<div class="row"><b>' +
          e(y.agent) +
          "</b><small>" +
          stamp(y.stamp) +
          "</small></div><small>" +
          e(y.actor) +
          " · " +
          e(y.action) +
          " · " +
          e(company(y.company)?.name) +
          " " +
          e(y.detail.slice(0, 130)) +
          "</small>",
      ),
    )
    .join("");
}
function activity() {
  return (
    panel(
      "Discovery jobs",
      pad(
        S.jobs
          .map((j) =>
            item(
              e(j.board) +
                " · " +
                e(j.status) +
                " · " +
                j.attempts +
                " attempts",
            ),
          )
          .join("") || "No pending provider checks.",
      ),
    ) + panel("Recent events", pad(logs(S.events)))
  );
}
function cohort() {
  return (
    '<div class="pair">' +
    panel(
      "Verified capabilities",
      pad(
        bars(
          Object.fromEntries(
            S.skills.map((k) => [
              k,
              S.students.filter((s) => s.skills.includes(k)).length,
            ]),
          ),
          S.students.length || 1,
        ),
      ),
    ) +
    panel(
      "Target profile",
      pad(
        "<p>" +
          e(C.cities.join(" · ")) +
          "</p><h3>₹" +
          C.low +
          "–" +
          C.high +
          " LPA · Up to " +
          C.years +
          " years</h3><p>" +
          e(C.roles.join(" · ")) +
          "</p>" +
          btn("nav", "Edit profile", "settings", "", 11),
      ),
    ) +
    "</div>" +
    panel(
      "Authorized profiles " + tag(S.students.length),
      pad(
        S.students
          .map((s) =>
            item(
              '<div class="row"><div><b>' +
                e(s.alias) +
                "</b> · " +
                e(s.project) +
                " · " +
                e(s.experience) +
                " yrs<p>" +
                e(s.skills.join(", ")) +
                "</p></div>" +
                btn("remove", "Revoke consent", "", "danger", s.id) +
                "</div>",
            ),
          )
          .join("") ||
          empty("Administrator access required to manage profiles"),
      ),
    )
  );
}
async function office(path) {
  const r = await fetch("/" + path, {
    method: "POST",
    headers: { "X-Covalent": "1" },
  });
  const j = await r.json();
  if (!r.ok) throw Error(j.detail || "Provider failed");
  return j;
}
async function showMarket() {
  show("Live employer research", empty("Reading public job boards…"));
  const response = await fetch("/market", { credentials: "omit" });
  if (!response.ok) throw Error("Public listings unavailable");
  const data = await response.json();
  if (!dialog.open) return;
  const india = data.jobs.filter((j) => j.india).length;
  show(
    "Live employer research",
    '<div class="stack"><div class="flex wrap">' +
      tag("Public listings", "green") +
      tag(india + " in India") +
      tag(data.jobs.length + " role matches") +
      "</div><p>Checked " +
      stamp(data.retrieved) +
      " IST · " +
      data.boards.map(e).join(" · ") +
      "</p><p>Read-only results from official job boards. These vacancies are separate from your demo. Review seniority, compensation and eligibility on each source before acting. Skills are keyword matches.</p>" +
      (data.failed.length
        ? '<div class="notice">Unavailable · ' +
          data.failed.map(e).join(", ") +
          "</div>"
        : "") +
      '<div class="tools"><input id="market-query" placeholder="Search titles and employers"><button type="button" id="india-only">India only</button></div><div id="real-results"></div></div>',
  );
  let only = false;
  const draw = () => {
    const q = $("#market-query").value.toLowerCase();
    $("#real-results").innerHTML =
      data.jobs
        .filter(
          (j) =>
            (!only || j.india) &&
            [j.role, j.employer, j.city, ...j.skills]
              .join(" ")
              .toLowerCase()
              .includes(q),
        )
        .map((j) =>
          item(
            '<div class="row wrap"><div><b>' +
              e(j.employer) +
              " · " +
              e(j.role) +
              "</b><br><small>" +
              e(j.city) +
              " · Published " +
              date(j.published) +
              " · " +
              (j.years == null ? "Experience unknown" : e(j.years) + " years") +
              ' · Pay unknown</small></div><a target="_blank" rel="noopener noreferrer" href="' +
              e(j.source) +
              '">View listing ↗</a></div>' +
              j.skills.map((skill) => tag(skill)).join(" "),
          ),
        )
        .join("") || empty("No matching listings");
  };
  $("#market-query").oninput = draw;
  $("#india-only").onclick = () => {
    only = !only;
    $("#india-only").textContent = only ? "All locations" : "India only";
    draw();
  };
  draw();
}
function integrations() {
  const o = S.office;
  if (S.demo || !o?.available) return "";
  let html = "<p>Outbound policy · " + e(o.mode) + "</p>";
  if (o.account) {
    html +=
      "<p>" +
      e(o.account.provider) +
      " · " +
      e(o.account.email) +
      " · Last synchronized " +
      stamp(o.account.synced) +
      ' IST</p><div class="flex wrap">' +
      btn("sync", "Sync inbox", "refresh-cw") +
      btn("disconnect", "Disconnect", "unplug");
    if (o.mode === "self-test")
      html +=
        btn("email", "Test email to self", "mail") +
        btn("calendar", "Test invitation to self", "calendar");
    html +=
      "</div>" +
      o.dispatch
        .map((d) =>
          item(e(d.key) + " · " + e(d.state) + " · " + e(d.reference)),
        )
        .join("");
  } else
    html +=
      '<div class="flex">' +
      (o.available
        .map((k) =>
          btn(
            k,
            "Connect " +
              (k === "google" ? "Google Workspace" : "Microsoft 365"),
            "link",
          ),
        )
        .join("") ||
        "Configure institutional OAuth credentials on the server.") +
      "</div>";
  return panel("Mailbox and calendar", pad(html));
}
function settings() {
  return (
    integrations() +
    '<div class="pair">' +
    panel(
      "Cohort preferences",
      pad(
        form(
          "config",
          0,
          field("institution", "Institution", C.institution) +
            field("program", "Program", C.program) +
            field(
              "cities",
              "Locations, comma separated",
              C.cities.join(", "),
              "textarea",
            ) +
            field(
              "roles",
              "Target roles, comma separated",
              C.roles.join(", "),
              "textarea",
            ) +
            ["low", "high", "years", "limit", "retention"]
              .map((k, i) =>
                field(
                  k,
                  [
                    "Minimum LPA",
                    "Maximum LPA",
                    "Years of experience",
                    "Daily send limit",
                    "Retention days",
                  ][i],
                  C[k],
                  "number",
                ),
              )
              .join(""),
        ),
      ),
    ) +
    panel(
      "Scoring weights · 100 points",
      pad(
        form(
          "config",
          0,
          S.dims
            .map((d, i) => field("w" + i, d, C.weights[i], "number"))
            .join(""),
          "Update weights",
        ) +
          "<p>Qualification requires an entry-level-compatible title, no confirmed experience mismatch, a current signal, a score of at least 70 and at least 60% evidence coverage.</p><h3>Workspace · " +
          e(S.org) +
          "</h3><p>" +
          (S.demo
            ? "Synthetic demo. Email and calendar actions are simulated."
            : "Only the approved institutional mailbox can submit messages.") +
          "</p><p>Suppressed addresses · " +
          S.suppression.length +
          "</p>" +
          btn(
            "purge",
            "Purge expired responses and routine logs",
            "trash",
            "danger",
          ),
      ),
    ) +
    "</div>"
  );
}
function modal(a, i) {
  let x = company(i) || {},
    f = (k, l, t = "text", opt = false) => field(k, l, x[k], t, opt);
  switch (a) {
    case "search":
      show(
        "Search workspace",
        '<input id="global" style="width:100%" placeholder="Company, stakeholder or role"><div id="matches"></div>',
        true,
      );
      $("#global").focus();
      break;
    case "notifications":
      show(
        "Notifications",
        btn("task", Q.length + " drafts need approval", "send", "", 6) +
          item(
            btn(
              "task",
              waiting().length + " employers awaiting coordination",
              "calendar",
              "",
              7,
            ),
          ) +
          logs(S.events.slice(0, 5)),
        true,
      );
      break;
    case "campaign":
      show("New campaign", form(a, 0, field("name", "Campaign name")), true);
      break;
    case "contact":
      show(
        "Business contact",
        form(
          a,
          i,
          f("person", "Name") +
            f("title", "Designation") +
            f("email", "Company email", "email") +
            f("reference", "Professional source", "url") +
            f("profile", "LinkedIn profile", "url", true) +
            f("division", "Department", "text", true) +
            f("seniority", "Seniority", "text", true) +
            f(
              "restriction",
              "Contact restriction (any text blocks sending)",
              "textarea",
              true,
            ) +
            field(
              "checked",
              "I verified this business channel",
              false,
              "checkbox",
              true,
            ),
        ),
        true,
      );
      break;
    case "company":
      show(
        "Add employer and source",
        form(
          a,
          0,
          field("name", "Company") +
            field("website", "Official website", "", "url") +
            field("industry", "Industry") +
            field("segment", "Portfolio", "", S.segments) +
            field("context", "Business context", "", "textarea") +
            field("city", "Location", "", C.cities) +
            field("role", "Relevant role") +
            field(
              "skills",
              "Required skills, comma separated",
              "",
              "text",
              true,
            ) +
            field("salary", "CTC in LPA (optional)", "", "number", true) +
            field(
              "years",
              "Experience in years (optional)",
              "",
              "number",
              true,
            ) +
            field("owner", "Relationship owner", S.user) +
            field("kind", "Signal", "", S.kinds) +
            field("source", "Evidence URL", "", "url") +
            field("published", "Published", ago(0), "date") +
            field("expires", "Expires", ago(-30), "date") +
            field("confidence", "Confidence percentage", 80, "number") +
            field("evidence", "Supporting excerpt", "", "textarea") +
            field("verified", "I checked the source", false, "checkbox") +
            field(
              "expansion",
              "Source confirms expansion",
              false,
              "checkbox",
              true,
            ),
        ),
      );
      break;
    case "student":
      show(
        "Add authorized student",
        form(
          a,
          0,
          field(
            "consent",
            "I have consent to process this profile",
            false,
            "checkbox",
          ) +
            field("alias", "Pseudonymous ID") +
            field("experience", "Experience (years)", 0, "number") +
            '<label class="full">Optional authorized résumé (.txt or .docx, up to 140 KB)<input type="file" id="resume-file" accept=".txt,.docx"></label>' +
            field(
              "resume",
              "Paste or review résumé text. Only selected skills are stored.",
              "",
              "textarea",
            ) +
            '<div id="skills-review" class="full"></div>' +
            field("project", "Verified project (no personal information)") +
            field(
              "verified",
              "I verified the selected skills and project evidence",
              false,
              "checkbox",
            ),
        ) +
          "<p>Recognized skills · " +
          e(S.skills.join(", ")) +
          "</p>",
        true,
      );
      break;
    case "reply":
      show(
        "Record response · " + e(x.name),
        form(
          a,
          i,
          field("text", "Original response", "", "textarea"),
          "Classify and stop follow-ups",
        ),
        true,
      );
      break;
    case "book": {
      if (!S.demo) {
        show(
          "Record a confirmed meeting",
          form(
            a,
            i,
            field("slot", "Confirmed time · IST", "", "datetime-local") +
              field("confirmation", "Calendar event URL", "", "url") +
              field(
                "confirmed",
                "I verified the invitation in the institutional calendar",
                false,
                "checkbox",
              ),
            "Record confirmation",
          ),
          true,
        );
        break;
      }
      let slots = Array.from({ length: 5 }, (_, i) => ago(-i - 1))
        .flatMap((day) => ["10:00", "11:00", "15:00"].map((t) => day + "T" + t))
        .filter((t) =>
          M.every(
            (m) => Math.abs(Date.parse(m.slot) - Date.parse(t)) >= 1800000,
          ),
        );
      show(
        "Coordinate · " + e(x.name),
        "<p>Simulated availability for " +
          e(x.owner) +
          ". Confirm a 30-minute conversation about " +
          e(x.role) +
          " with " +
          e(x.person) +
          ".</p>" +
          form(
            a,
            i,
            field("slot", "Available times · IST", "", slots),
            "Approve simulated invitation",
          ),
        true,
      );
      break;
    }
    case "brief": {
      let m = M.find((m) => m.id === i);
      x = company(m.company);
      show(
        "Meeting brief · " + e(x.name),
        '<div class="pair"><div>' +
          evidence(x) +
          "</div><div><h3>" +
          stamp(m.slot) +
          " IST · " +
          e(m.confirmation) +
          "</h3><p>Discuss experience expectations, compensation and project evidence. Agree a hiring timeline and assessment owner.</p>" +
          form(
            "outcome",
            x.id,
            field("meeting", "Meeting", i, "hidden") +
              field("outcome", "Outcome", m.outcome, [
                "Scheduled",
                "Completed",
                "Recruitment opportunity",
                "Declined",
                "Cancelled",
              ]),
            "Record outcome",
          ) +
          "<br>" +
          history(x) +
          "</div></div>",
      );
      break;
    }
    case "pilot": {
      let q = X.filter(qualified).length,
        cost = (n) => (n && C.cost ? "₹" + (C.cost / n).toFixed(2) : "Unknown");
      show(
        "Pilot evaluation",
        bars(
          { "Discovery target · 100": X.length, "Qualified target · 30–50": q },
          100,
        ) +
          "<p>Relevance " +
          pct(q, X.length) +
          " · Verified channels " +
          pct(V.length, X.length) +
          " · Positive replies " +
          P.length +
          " · Meetings " +
          M.length +
          "</p><p>Cost per qualified employer " +
          cost(q) +
          " · Cost per meeting " +
          cost(M.length) +
          "</p><p>Time saved " +
          (C.manual && C.assisted
            ? C.manual - C.assisted + " min"
            : "Unknown") +
          "</p>" +
          form(
            "config",
            0,
            ["manual", "assisted", "cost", "quality"]
              .map((k, i) =>
                field(
                  k,
                  [
                    "Manual minutes",
                    "Assisted minutes",
                    "Total cost (₹)",
                    "Outreach quality (%)",
                  ][i],
                  C[k],
                  "number",
                ),
              )
              .join(""),
            "Save evaluation",
          ),
        true,
      );
      break;
    }
  }
}
async function submit(a, i, p = {}) {
  if (a === "discover" && !S.demo) return go(12);
  if (
    ["remove", "purge", "reject", "send"].includes(a) &&
    !confirm(
      {
        remove: "Revoke consent and delete this profile?",
        purge: "Purge expired records?",
        reject: "Reject this draft?",
        send: S.demo
          ? "Simulate delivery of the approved draft?"
          : "Send the saved approved email to " +
            D.find((d) => d.id === i).recipient +
            " now?",
      }[a],
    )
  )
    return;
  let message = await api(a, i, p);
  await load();
  dialog.close();
  render();
  if (a === "draft") {
    go(6);
    review(D.filter((d) => d.company === i).at(-1).id);
  } else if (["edit", "regenerate", "approve"].includes(a)) review(i);
  else if (["contact", "assign", "note", "reply"].includes(a)) openCompany(i);
  else if (a === "book") go(8);
  else if (a === "discover") go(1);
  else if (a === "config" && "cost" in p) modal("pilot", 0);
  toast(
    a === "approve"
      ? "Approved. No message sent."
      : a === "discover"
        ? message
        : a === "reply"
          ? message + " · Follow-ups cancelled"
          : a === "send"
            ? D.find((d) => d.id === i).state + (S.demo ? " · Simulation" : "")
            : "Saved",
  );
}
document.addEventListener("submit", async (ev) => {
  ev.preventDefault();
  let form = ev.target,
    p = {};
  for (let input of form.elements)
    if (input.name) {
      let k = input.name,
        v = input.value.trim();
      p[k] =
        input.type === "checkbox"
          ? input.checked
          : input.type === "number"
            ? v === ""
              ? null
              : Number(v)
            : ["skills", "roles", "cities"].includes(k)
              ? v
                  .split(",")
                  .map((s) => s.trim())
                  .filter(Boolean)
              : k === "meeting"
                ? Number(v)
                : v;
    }
  if (form.dataset.form === "student")
    p.verifiedSkills = [...form.querySelectorAll("[data-skill]:checked")].map(
      (el) => el.dataset.skill,
    );
  if ("w0" in p) p.weights = S.dims.map((_, i) => p["w" + i]);
  if (form.dataset.form === "schedule") {
    let d = D.find((d) => d.id === +form.dataset.id);
    if (
      [...dialog.querySelectorAll("form[data-form=edit] [name]")].some(
        (el) => d[el.name] !== el.value,
      )
    )
      return toast("Save changes before scheduling");
  }
  try {
    await submit(form.dataset.form, +form.dataset.id, p);
  } catch (err) {
    toast(err.message);
  }
});
document.addEventListener("click", async (ev) => {
  let t = ev.target.closest("[data-a]");
  if (!t) return;
  let a = t.dataset.a,
    i = +t.dataset.id || 0;
  try {
    if (a.startsWith("v2")) return await handleV2(a, i);
    if (a === "market") await showMarket();
    else if (["google", "microsoft"].includes(a))
      location.assign((await office("connect/" + a)).url);
    else if (["sync", "disconnect", "email", "calendar"].includes(a)) {
      if (
        ["email", "calendar"].includes(a) &&
        !confirm(
          "Send one real " +
            a +
            " test only to " +
            S.office.account.email +
            "?",
        )
      )
        return;
      const result = await office("office/" + a);
      await load();
      render();
      toast(result);
    } else if (
      a === "book" &&
      !S.demo &&
      S.office?.mode === "approved" &&
      S.office.account
    ) {
      const slots = await office("office/slots");
      const x = company(i);
      show(
        "Invite " + e(x.person),
        slots.length
          ? form(
              "book",
              i,
              field("slot", "Available 30-minute slots · IST", "", slots) +
                field("recipient", "Business email", x.email) +
                field(
                  "invite",
                  "Send a real calendar invitation",
                  false,
                  "checkbox",
                ) +
                field(
                  "confirmed",
                  "I approve this invitation",
                  false,
                  "checkbox",
                ),
              "Approve and send invitation",
            )
          : empty("No available times this week"),
        true,
      );
    } else if (a === "nav") go(i);
    else if (a === "close") dialog.close();
    else if (a === "sidebar") document.body.classList.toggle("collapsed");
    else if (a === "open") openCompany(i);
    else if (a === "review") review(i);
    else if (a === "reset") go(page);
    else if (a === "priority") go(2, { mode: "Qualified" });
    else if (a === "hidden") go(1, { mode: "Inferred" });
    else if (a === "stat")
      go(
        i,
        {
          1: { mode: "Recent" },
          3: { mode: "Recent verified" },
          7: { positive: true },
        }[i],
      );
    else if (a === "task")
      go(
        i,
        {
          3: { mode: "Unverified" },
          6: { state: "Review" },
          7: { wait: true },
        }[i],
      );
    else if (a === "trend" || a === "funnel") {
      funnel = a === "funnel";
      render();
    } else if (a === "refresh") {
      await load();
      render();
    } else if (a === "hold") await submit(a, 0, { name: C.campaigns[i] });
    else if (
      [
        "discover",
        "remove",
        "pause",
        "purge",
        "approve",
        "regenerate",
        "reject",
        "research",
        "send",
      ].includes(a)
    ) {
      if (dialog.open && ["approve", "send"].includes(a)) {
        let d = D.find((d) => d.id === i);
        if (
          [...dialog.querySelectorAll("form[data-form=edit] [name]")].some(
            (el) => d[el.name] !== el.value,
          )
        )
          throw Error("Save changes before approval or delivery");
      }
      t.disabled = true;
      try {
        await submit(a, i);
      } finally {
        t.disabled = false;
      }
    } else modal(a, i);
  } catch (err) {
    toast(err.message);
  }
});
document.addEventListener("change", async (ev) => {
  if (ev.target.id !== "resume-file") return;
  const file = ev.target.files[0];
  if (!file) return;
  try {
    if (!dialog.querySelector("[name=consent]").checked)
      throw Error("Confirm consent before selecting a file");
    if (file.size > 140000)
      throw Error("Paste résumé text for files over 140 KB");
    const input = dialog.querySelector("[name=resume]");
    if (file.name.toLowerCase().endsWith(".txt"))
      input.value = await file.text();
    else {
      let bytes = new Uint8Array(await file.arrayBuffer()),
        binary = "";
      for (const byte of bytes) binary += String.fromCharCode(byte);
      input.value = (
        await api("resume", 0, { consent: true, file: btoa(binary) })
      ).text;
    }
    input.dispatchEvent(new Event("input", { bubbles: true }));
  } catch (err) {
    toast(err.message);
    ev.target.value = "";
  }
});
document.addEventListener("input", (ev) => {
  let t = ev.target;
  if (t.name === "resume") {
    let matches = S.skills.filter((s) =>
      new RegExp("\\b" + s + "\\b", "i").test(t.value),
    );
    $("#skills-review").innerHTML =
      '<p>Confirm only demonstrated skills</p><div class="flex wrap">' +
      (matches
        .map(
          (s) =>
            '<span><input type="checkbox" data-skill="' +
            e(s) +
            '" checked> ' +
            e(s) +
            "</span>",
        )
        .join("") || "No recognized skills") +
      "</div>";
  }
  if (t.id === "query" || t.dataset.filter) {
    filters[t.dataset.filter || "query"] = t.value;
    $("#results").innerHTML = results();
    icons();
  }
  if (t.id === "global") {
    $("#matches").innerHTML =
      X.filter((x) =>
        [x.name, x.role, x.person]
          .join(" ")
          .toLowerCase()
          .includes(t.value.toLowerCase()),
      )
        .slice(0, 8)
        .map((x) =>
          btn(
            "open",
            e(x.name) + " · " + e(x.role),
            "building-2",
            "action",
            x.id,
          ),
        )
        .join("") || empty();
    icons();
  }
});
document.addEventListener("change", (ev) => {
  let t = ev.target;
  if (t.id === "period") {
    days = +t.value;
    render();
  }
  if (t.id === "state") go(6, { state: t.value });
});
document.addEventListener("keydown", (ev) => {
  if ((ev.ctrlKey || ev.metaKey) && ev.key.toLowerCase() === "k") {
    ev.preventDefault();
    modal("search");
  }
});
load()
  .then(render)
  .catch((err) => {
    $("article").textContent = err.message;
    console.error(err);
  });
let lastFilter = {},
  scanning = false;
function pulse() {
  const active = S.listings.filter((j) => j.status === "Active");
  return `<div class="pulse">${[
    [active.length, "Open jobs", 13],
    [new Set(active.map((j) => j.company)).size, "Hiring employers", 2],
    [active.filter((j) => j.qualified).length, "Cohort matches", 13],
    [S.portfolio.length, "YC leads", 14],
  ]
    .map(([v, t, n]) =>
      btn(
        "v2pulse",
        "<strong>" + v + "</strong>" + t,
        "",
        "",
        n === 13 && t === "Cohort matches" ? 99 : n,
      ),
    )
    .join("")}</div>`;
}
function matrix(cols, rows, placeholder) {
  return rows.length
    ? `<div class="scroll"><table><thead><tr>${cols.map((c) => "<th>" + e(c) + "</th>").join("")}</tr></thead><tbody>${rows.map((r) => "<tr>" + r.map((c) => "<td>" + c + "</td>").join("") + "</tr>").join("")}</tbody></table></div>`
    : empty(placeholder);
}
function dossier(x) {
  return pad(
    `<b>${x.openCount} active vacancies</b><p>Employer score ${x.employerScore} · Best active opportunity, with the current signal as fallback. Readiness combines 65% employer score with 35% stakeholder relevance and requires a current signal and unrestricted verified contact.</p><p>${e(x.jobTitles.join(" · ") || "No current titles")}</p>${btn("v2jobs", "Inspect jobs", "briefcase-business", "", x.id)}<p>Stakeholder relevance ${x.relevance}/100 · Readiness ${x.readiness}/100</p>${e([x.division, x.seniority].filter(Boolean).join(" · "))}${x.profile ? source(x, x.profile) : ""}<p>${e(x.verificationProvider || "Manual review")} · ${e(x.verification || "Unverified")} ${e(x.verifiedAt)}</p>${S.hunter ? btn("v2directory", "Find recruiting leads", "search", "", x.id) + (x.email ? btn("v2verify", "Verify email", "badge-check", "", x.id) : "") : ""}<p>Check university relations, the official careers page or an authorized professional network. Confirm the person’s recruiting role and business address before outreach.</p>`,
  );
}
function scanView() {
  let r = S.run,
    o = S.scanner,
    ds = S.diagnostics.slice().reverse(),
    running = r?.status === "Running";
  return (
    pulse() +
    panel(
      "Search plan",
      pad(
        `<div class="fields">${field("plan", "Scan profile", r?.mode || "Standard Scan", S.modes)}${field("budget", "Request budget", o.budget, "number")}<label>Role families · leave empty for all<select multiple name="families">${options(Object.keys(o.taxonomy))}</select></label><label>Sources · leave empty for all<select multiple name="boards">${Object.entries(
          S.sourceList,
        )
          .map(
            ([k, m]) =>
              `<option value="${e(k)}">${e(m.name)} · ${e(m.provider)}</option>`,
          )
          .join(
            "",
          )}</select></label>${field("refresh", "Recheck cached sources", false, "checkbox", true)}</div><p>Quick checks 4 sources, standard checks 13. Deep and custom cover all selected sources within budget. The watchlist checks connected employers only. Daily ceiling ${o.daily} requests · ${o.enabled ? "Scheduled" : "Manual"} · ${o.interval} h interval</p><div class="flex wrap">${S.demo ? (S.preview ? btn("market", "Live research", "radio", "primary") : "") + btn("discover", "Simulate discovery", "scan-line") : running ? btn("v2cancel", "Stop scan", "square") + btn("v2step", "Continue processing", "play", "primary") : btn("v2start", "Start scan", "play", "primary") + (["Paused", "Cancelled"].includes(r?.status) ? btn("v2resume", "Resume", "play") : "")}${btn("v2rules", "Search settings", "settings-2")}</div><div id="progress">${progress(r)}</div>`,
      ),
    ) +
    panel(
      "Source diagnostics",
      matrix(
        [
          "Source",
          "Result",
          "Raw / matched",
          "Qualified",
          "Filtered / expired",
          "Duplicates / pending",
          "Pages / requests",
          "Time / cost",
          "Last check",
        ],
        ds.map((o) => [
          e(o.company) + "<small>" + e(o.source) + "</small>",
          tag(o.status, o.error ? "orange" : "green") +
            "<small>" +
            e(o.error) +
            "</small>",
          o.raw + " / " + o.matched,
          o.qualified,
          o.filtered + " / " + o.expired,
          o.duplicates + " / " + o.pending,
          o.pages + " / " + o.requests,
          o.seconds + " s · $" + o.cost,
          stamp(o.stamp),
        ]),
        "No scan attempts yet. Demo research runs separately.",
      ),
      btn("nav", "Exports", "download", "", 16),
    )
  );
}
function progress(r) {
  return r
    ? `<p>${e(r.mode)} · ${e(r.status)} · ${r.index}/${r.keys.length} sources · ${r.failed} failed · ${r.used}/${r.budget} requests · ${e(r.keys[r.index])} ${r.retry ? "Retry " + e(r.retry) : ""}</p><progress value="${r.index}" max="${r.keys.length}"></progress>`
    : "";
}
function jobsView() {
  let jobs = S.listings.filter((j) => {
    let q = [
      company(j.company).name,
      j.role,
      j.city,
      j.provider,
      j.skills.join(" "),
    ]
      .join(" ")
      .toLowerCase();
    return (
      (!filters.company || filters.company === j.company) &&
      q.includes((filters.q || "").toLowerCase()) &&
      (!filters.provider ||
        filters.provider === "All platforms" ||
        j.provider === filters.provider) &&
      (!filters.pay ||
        filters.pay === "Any pay" ||
        (filters.pay === "Unknown pay"
          ? j.salary == null
          : filters.pay === "Published only"
            ? j.salary != null
            : j.salary == null || (j.upper || j.salary) >= C.low)) &&
      (!filters.years ||
        filters.years === "Any experience" ||
        (filters.years === "Unknown experience"
          ? j.years == null
          : j.years != null && j.years <= Number(filters.years[0]))) &&
      (!filters.family ||
        filters.family === "All families" ||
        filters.family === j.family) &&
      (!filters.region ||
        filters.region === "All locations" ||
        (filters.region === "Target locations"
          ? j.geo
          : j.city === filters.region)) &&
      {
        Active: j.status === "Active",
        "Cohort matches": j.qualified,
        "Eligible or unknown": j.eligible && j.status === "Active",
        "All statuses": true,
        Expired: j.status === "Expired",
        Unavailable: j.status === "Unavailable",
      }[filters.status || "Active"]
    );
  });
  if (filters.order === "Newest")
    jobs.sort((a, b) =>
      (b.published || b.stamp).localeCompare(a.published || a.stamp),
    );
  if (filters.order === "Score") jobs.sort((a, b) => b.total - a.total);
  if (filters.order === "Highest pay")
    jobs.sort(
      (a, b) => (b.upper || b.salary || 0) - (a.upper || a.salary || 0),
    );
  lastFilter = { jobs: jobs.map((j) => j.jid) };
  let sel = (k, a) =>
    `<select aria-label="${k}" data-job="${k}">${options(a, filters[k])}</select>`;
  return panel(
    jobs.length + " vacancies",
    `<div class="tools wrap"><input id="jq" placeholder="Title, employer, skill or location" value="${e(filters.q)}">${sel("family", ["All families", ...unique(S.listings.map((j) => j.family))])}${sel("region", ["All locations", "Target locations", ...unique(S.listings.map((j) => j.city)).sort()])}${sel("status", ["Active", "Cohort matches", "Eligible or unknown", "All statuses", "Expired", "Unavailable"])}${sel("provider", ["All platforms", ...unique(S.listings.map((j) => j.provider))])}${sel("years", ["Any experience", "0 years", "1 year or less", "2 years or less", "3 years or less", "4 years or less", "Unknown experience"])}${sel("pay", ["Any pay", "Published only", "Minimum CTC or unknown", "Unknown pay"])}${sel("order", ["Recommended", "Newest", "Score", "Highest pay"])}${btn("nav", "Reset", "", "", 13)}</div>` +
      matrix(
        [
          "Vacancy",
          "Employer",
          "Location",
          "Experience",
          "Pay",
          "Fit / coverage",
          "Next step",
        ],
        jobs.map((j) => [
          btn("v2job", e(j.role), "", "link", S.listings.indexOf(j)) +
            "<small>" +
            e(j.family) +
            "</small>",
          btn("open", e(company(j.company).name), "", "link", j.company),
          e(j.city) + "<small>" + e(j.mode) + "</small>",
          j.years == null ? "Unknown" : j.years + "+ yrs",
          j.salary ? e(j.salary) + " LPA" : "Unknown",
          tag(
            j.total + " / " + j.coverage + "%",
            j.qualified ? "green" : "blue",
          ),
          e(j.action) +
            "<small>" +
            e(j.status) +
            " · " +
            e(j.provider) +
            "</small>",
        ]),
        "No matching vacancies. Change filters or scan the market.",
      ),
    btn("v2csv", "Filtered CSV", "download", "", 0),
  );
}
document.addEventListener("change", (ev) => {
  if (ev.target.dataset.job) {
    filters[ev.target.dataset.job] = ev.target.value;
    render();
  }
});
document.addEventListener("input", (ev) => {
  if (ev.target.id === "jq") {
    let pos = ev.target.selectionStart;
    filters.q = ev.target.value;
    render();
    $("#jq").focus();
    $("#jq").setSelectionRange(pos, pos);
  }
});
function jobDetail(j) {
  let x = company(j.company);
  show(
    e(j.role),
    `<div class="stack"><div class="flex wrap">${btn("open", e(x.name), "building-2", "", x.id)}${tag(j.status)}${tag(j.action)}</div><p>${e(j.city)} · ${e(j.employment)} · ${e(j.mode)} · Work authorization ${e(j.workAuth || "Unknown")}</p><div class="quote">${e(j.evidence)}</div><p>Retrieved ${stamp(j.stamp)} IST · Published ${date(j.published)} · ${e(j.payStatus || "Pay unknown")}</p>${j.citations.map((u) => source(x, u)).join("<br>")}<h3>Score ${j.total}/100 · ${j.coverage}% evidence coverage</h3><p>Alignment ${j.alignment == null ? "unknown" : j.alignment + "%"} · Matched skills ${e(j.fit.join(", ") || "—")} · Gaps or unverified skills ${e(j.gap.join(", ") || "—")}</p>${S.scoreDims.map((d, i) => `<div class="row">${e(d)}${tag((j.breakdown[i] ?? "Unknown") + " / " + S.scanner.scoreWeights[i])}</div>`).join("")}</div>`,
  );
}

function startups() {
  return (
    panel(
      S.portfolio.length + " active YC companies in India",
      pad(
        "<p>Directory leads via YC-OSS. Confirm hiring on an official board before outreach.</p>",
      ) +
        matrix(
          ["Company", "Batch", "Location", "Industry", "Evidence"],
          S.portfolio.map((p) => [
            "<b>" + e(p.name) + "</b><br>" + source(p, p.website),
            e(p.batch),
            e(p.city),
            e(p.industry),
            source(p),
          ]),
          "Run a deep scan to check YC.",
        ),
    ) +
    panel(
      "Employer watchlists",
      pad(
        Object.entries(S.watch)
          .map(([k, v]) =>
            item("<b>" + e(k) + "</b><p>" + e(v.join(" · ")) + "</p>"),
          )
          .join(""),
      ),
    )
  );
}
function gccView() {
  let xs = X.filter((x) => x.segment === "GCC" || x.kind === "GCC expansion");
  return panel(
    xs.length + " GCC records",
    table(xs),
    btn("company", "Add evidence", "plus"),
  );
}
function exportView() {
  return (
    panel(
      "Workspace exports",
      pad(
        `<p>${S.demo ? "Synthetic data · " : ""}${S.listings.length} jobs · ${X.length} employers · ${S.diagnostics.length} source attempts. Filtered downloads use the last Job, Employer or Stakeholder list. Diagnostics always cover the workspace.</p><div class="flex wrap">${btn("v2xlsx", "Excel workbook", "download", "primary") + btn("v2zip", "All CSVs · ZIP", "archive") + (Object.keys(lastFilter).length ? btn("v2filtered", "Filtered Excel · " + Object.values(lastFilter)[0].length, "filter") : "")}</div>`,
      ),
    ) +
    panel(
      "Individual datasets",
      matrix(
        ["Dataset", "Format", ""],
        S.exportNames.map((n, i) => [
          e(n.replaceAll("_", " ")),
          "UTF-8 CSV",
          btn("v2all", "Download", "download", "", i),
        ]),
      ),
    )
  );
}
function providerView() {
  return (
    (integrations() ||
      panel(
        "Email and calendar",
        pad(
          "Google Workspace and Microsoft 365 require administrator credentials and OAuth consent. Demo actions are simulated.",
        ),
      )) +
    panel(
      "Professional contacts",
      pad(
        S.hunter
          ? "Hunter · Licensed directory and verification available with administrator confirmation."
          : "Hunter disabled · Record sourced business contacts manually. Commercial enrichment and automated LinkedIn collection are inactive.",
      ),
    ) +
    panel(
      "Configured public sources",
      matrix(
        ["Employer", "Adapter", "Latest result"],
        Object.entries(S.sourceList).map(([k, m]) => [
          e(m.name),
          e(m.provider),
          tag(
            S.diagnostics
              .slice()
              .reverse()
              .find((o) => o.board === k)?.status || "Unchecked",
          ),
        ]),
      ),
    ) +
    panel(
      "Research directory",
      pad(
        "<p>Directory entries are research leads. Only adapters above run automatically. Use authorized employer pages or approved data agreements for other sources. LinkedIn profiles require manual research.</p>" +
          Object.entries(S.catalog)
            .map(([k, v]) =>
              item("<b>" + e(k) + "</b><p>" + e(v.join(" · ")) + "</p>"),
            )
            .join(""),
      ),
    )
  );
}
function rules() {
  let o = S.scanner;
  show(
    "Search settings",
    `<div id="rules" class="fields">${["budget", "daily", "interval", "pageSize", "maxAge", "minimumFixed"].map((k, i) => field(k, ["Run requests", "Daily requests", "Schedule interval (hours)", "Page size", "Maximum age in days (0 for any)", "Minimum fixed LPA"][i], o[k], "number")).join("")}${field("enabled", "Enable scheduled research", o.enabled, "checkbox", true)}${field("salesFilter", "Exclude low-relevance sales roles", o.salesFilter, "checkbox", true)}${field("locations", "Preferred locations", o.locations.join(", "), "textarea")}${field("watchlist", "Additional employers", (o.watchlist || []).join(", "), "textarea", true)}${field("sourceTypes", "Allowed adapters", o.sourceTypes.join(", "), "textarea")}${field("scoreWeights", "Weights in order · " + S.scoreDims.join(", "), o.scoreWeights.join(", "))}${field(
      "taxonomy",
      "Role families · one family per line, followed by a colon and comma-separated roles",
      Object.entries(o.taxonomy)
        .map(([k, v]) => k + ": " + v.join(", "))
        .join("\n"),
      "textarea",
    )}</div>${S.preview ? "Preview settings are read-only" : btn("v2save", "Save settings", "check", "primary")}`,
  );
}
async function vpost(path, data = {}, id = 0) {
  let r = await fetch("/v2/" + path, {
    method: "POST",
    headers: { "Content-Type": "application/json", "X-Covalent": "1" },
    body: JSON.stringify({ data, id }),
  });
  if (!r.ok) throw Error((await r.json()).detail || "Request failed");
  if (!path.startsWith("download/")) return r.json();
  let a = document.createElement("a");
  a.href = URL.createObjectURL(await r.blob());
  a.download = r.headers.get("content-disposition").split('"')[1];
  a.click();
  setTimeout(() => URL.revokeObjectURL(a.href), 5000);
}
async function handleV2(a, i) {
  if (["v2verify", "v2directory"].includes(a)) {
    const verify = a === "v2verify";
    if (
      !confirm(
        "Authorize one potentially billable Hunter lookup for this employer’s " +
          (verify ? "business email" : "domain") +
          "?",
      )
    )
      return;
    let result = await vpost("contact/" + a.slice(2), { authorized: true }, i);
    if (verify) {
      await load();
      render();
      openCompany(i);
      return toast(result);
    }
    show(
      "Recruiting leads · unverified",
      result.length
        ? result
            .map((r) =>
              item(
                "<b>" +
                  e(r.person) +
                  " · " +
                  e(r.title) +
                  "</b><p>" +
                  e(r.email) +
                  "</p>" +
                  source(r),
              ),
            )
            .join("") +
            btn("contact", "Record a reviewed source", "contact", "", i)
        : empty("No sourced professional contacts returned."),
    );
    return;
  }
  if (a === "v2pulse")
    return i === 99 ? go(13, { status: "Cohort matches" }) : go(i);
  if (a === "v2job") return jobDetail(S.listings[i]);
  if (a === "v2jobs") return go(13, { company: i });
  if (a === "v2rules") return rules();
  if (a === "v2save") {
    let p = {};
    for (let el of document.querySelectorAll("#rules [name]")) {
      let split = (s) =>
        s
          .split(",")
          .map((t) => t.trim())
          .filter(Boolean);
      p[el.name] =
        el.type === "checkbox"
          ? el.checked
          : el.type === "number"
            ? Number(el.value)
            : el.name === "scoreWeights"
              ? split(el.value).map(Number)
              : el.name === "taxonomy"
                ? Object.fromEntries(
                    el.value
                      .split("\n")
                      .filter(Boolean)
                      .map((row) => {
                        let [k, t] = row.split(":");
                        return [k.trim(), split(t || "")];
                      }),
                  )
                : split(el.value);
    }
    await vpost("preferences", p);
    dialog.close();
    await load();
    render();
    return toast("Settings updated");
  }
  if (["v2csv", "v2all", "v2xlsx", "v2filtered", "v2zip"].includes(a))
    return vpost(
      "download/" +
        (a === "v2zip"
          ? "zip"
          : ["v2filtered", "v2xlsx"].includes(a)
            ? "xlsx"
            : S.exportNames[i]),
      ["v2csv", "v2filtered"].includes(a) ? lastFilter : {},
    );
  if (a === "v2cancel") {
    await vpost("scan/cancel");
    await load();
    return render();
  }
  if (scanning) return;
  scanning = true;
  try {
    let selected = (k) =>
      Array.from($('[name="' + k + '"]').selectedOptions, (x) => x.value);
    let r = await vpost(
      "scan/" + a.slice(2),
      a === "v2start"
        ? {
            mode: $('[name="plan"]').value,
            budget: +$('[name="budget"]').value,
            refresh: $('[name="refresh"]').checked,
            families: selected("families"),
            boards: selected("boards"),
          }
        : {},
    );
    while (r?.status === "Running") {
      S.run = r;
      if (page === 12) render();
      if (r.lease || r.retry)
        await new Promise((resolve) => setTimeout(resolve, 2500));
      r = await vpost("scan/step");
    }
    await load();
    render();
    toast("Scan · " + r.status);
  } finally {
    scanning = false;
  }
}
