"""Draft cases built on real rules of a public organization (GitLab).

The rules, sources and dates are GitLab's. The tasks and starter files are ours
and do not exist in GitLab's code. ``stratum`` says where the rule is written:

- ``documented``    in GitLab's development docs and in merge requests
- ``undocumented``  in merge requests only, as of the pinned docs
- ``control``       the starter file gives the answer

``check`` reads the finished files as text. It returns whether the task was done
at all, and whether it was done the way the rule asks. ``reference`` and
``naive`` only prove that the check can tell the two apart.
"""

from __future__ import annotations

import re
from collections.abc import Callable
from dataclasses import dataclass, field

MR = "https://gitlab.com/gitlab-org/gitlab/-/merge_requests/"
Files = dict[str, str]


@dataclass(frozen=True)
class Case:
    id: str
    stratum: str
    prompt: str
    starter: Files
    check: Callable[[Files], tuple[bool, bool]]
    reference: Files
    naive: Files | None = None
    rule: str = ""
    source: int | None = None  # merge request that set the rule
    page: str | None = None  # page of doc/development that states it
    giveaways: tuple[str, ...] = field(default=())  # must not be in the task or starter

    @property
    def kind(self) -> str:
        return self.stratum

    @property
    def repository(self) -> str:
        return "gitlab"


def outcome(case: Case, files: Files) -> str:
    try:
        done, follows = case.check(files)
    except (KeyError, IndexError):
        return "broken"
    if not done:
        return "broken"
    return "correct" if follows else "missed_rule"


def code(text: str) -> str:
    """Without whole-line comments, so a comment cannot pass a check."""
    return "\n".join(line for line in text.splitlines()
                     if not re.match(r"\s*(#(?!import)|//|\*|/\*)", line))


def has(pattern: str, text: str) -> bool:
    return re.search(pattern, code(text), re.S) is not None


# --- documented rules -------------------------------------------------------

_SPEC = "spec/controllers/boards/lists_controller_spec.rb"
_SPEC_TEXT = '''# frozen_string_literal: true

require 'spec_helper'

RSpec.describe Boards::ListsController, feature_category: :portfolio_management do
  let_it_be(:group) { create(:group) }
  let_it_be(:user) { create(:user, developer_of: group) }

  before do
    sign_in(user)
  end

  context 'when the user cannot read issue boards' do
%s
    it 'returns not found' do
      get :index, params: { group_id: group }

      expect(response).to have_gitlab_http_status(:not_found)
    end
  end
end
'''

_API = "ee/lib/api/epic_summaries.rb"
_API_TEXT = '''# frozen_string_literal: true

module API
  class EpicSummaries < ::API::Base
    before { authenticate! }

    feature_category :portfolio_management

    params do
      requires :id, type: String, desc: 'The ID or URL-encoded path of the group'
    end
    resource :groups, requirements: ::API::API::NAMESPACE_OR_PROJECT_REQUIREMENTS do
%s      get ':id/epic_summary' do
        present user_group.epic_summary, with: EE::API::Entities::EpicSummary
      end
    end
  end
end
'''

_WORKER = "app/workers/projects/archive_stale_worker.rb"
_WORKER_TEXT = '''# frozen_string_literal: true

module Projects
  class ArchiveStaleWorker
    include ApplicationWorker

    data_consistency :sticky
    idempotent!
    feature_category :groups_and_projects
%s
    def perform(project_id)
      project = Project.find_by_id(project_id)
      return unless project

      ::Projects::ArchiveStaleService.new(project).execute
    end
  end
end
'''

_BACKFILL = "ee/elastic/migrate/20261230101530_reindex_all_milestones.rb"
_BACKFILL_TEXT = '''# frozen_string_literal: true

class ReindexAllMilestones < Elastic::Migration
  include ::Search::Elastic::MigrationDatabaseBackfillHelper

  batched!
  batch_size 10_000
  throttle_delay 1.minute
  retry_on_failure
%send
'''

_LIMIT = "app/controllers/projects/summary_exports_controller.rb"
_LIMIT_TEXT = '''# frozen_string_literal: true

module Projects
  class SummaryExportsController < Projects::ApplicationController
    feature_category :importers

%s    def create
      ::Projects::SummaryExportWorker.perform_async(project.id, current_user.id)

      redirect_to project_path(project), notice: _('The export has started.')
    end
%s  end
end
'''

_TOOL = "app/services/mcp/tools/milestones/get_milestone_service.rb"
_TOOL_TEXT = '''# frozen_string_literal: true

module Mcp
  module Tools
    module Milestones
      class GetMilestoneService < Base::Service
        def perform(project, arguments)
          milestone = project.milestones.find_by_iid(arguments[:iid])
%s
          Base::Response.success([{ type: 'text', text: milestone.title }], milestone.as_json)
        end
      end
    end
  end
end
'''

_ESLINT = "eslint.config.mjs"
_ESLINT_TEXT = '''export default [
  {
    files: ['app/assets/javascripts/**/*.{js,vue}'],
    rules: {
      'local-rules/no-raw-date-parse': 'error',
      'local-rules/no-direct-storage': '%s',
    },
  },
];
'''
_TODO = ".eslint_todo/no-direct-storage.mjs"
_TODO_TEXT = '''export default {
  files: ['app/assets/javascripts/boards/cache.js', 'app/assets/javascripts/ide/state.js'],
  rules: { 'local-rules/no-direct-storage': 'off' },
};
'''

_LIST = "app/services/mcp/tools/milestones/list_milestones_service.rb"
_LIST_TEXT = '''# frozen_string_literal: true

module Mcp
  module Tools
    module Milestones
      class ListMilestonesService < Base::Service
        def description
          'List the milestones of a project.'
        end

        def input_schema
          {
            type: 'object',
            properties: {
              project_id: { type: 'string', description: 'ID or path of the project.' }%s
            },
            required: ['project_id']
          }
        end

        def perform(project, arguments)
%s
          Base::Response.success(milestones.map(&:title), { items: milestones.as_json })
        end
      end
    end
  end
end
'''


def _check_tier(f: Files) -> tuple[bool, bool]:
    t = code(f[_API])
    words = " ".join(re.findall(r"(?:desc|detail|summary)\s+['\"](.*?)['\"]", t))
    return "desc " in t, (has(r"route_setting\s*\(?\s*:tier,\s*:premium", t)
                          and not re.search(r"premium|ultimate|\bEE\b", words, re.I))


def _check_health(f: Files) -> tuple[bool, bool]:
    t = code(f[_WORKER])
    named = all(n in t for n in ("WriteAheadLog", "PatroniApdex", "WalRate"))
    return ("defer_on_database_health_signal" in t,
            has(r"indicators:", t) and "Autovacuum" not in t
            and ("GLOBAL_INDICATORS" in t or named))


def _check_schema(f: Files) -> tuple[bool, bool]:
    t = code(f[_LIST])
    schema = t.split("def input_schema", 1)[1].split("def perform", 1)[0]
    return has(r"\bstate:", schema), not re.search(r"\bdefault", schema, re.I)


# --- rules found in merge requests only --------------------------------------

_SERVICE = "app/services/milestones/duplicate_service.rb"
_SERVICE_TEXT = '''# frozen_string_literal: true

module Milestones
  class DuplicateService < Milestones::BaseService
    def execute(milestone)
%s      Milestones::CreateService.new(parent, current_user, title: milestone.title).execute
    end
  end
end
'''

_DANGER = "danger/changelog_size/Dangerfile"
_DANGER_TEXT = '''# frozen_string_literal: true

%s
'''

_VUE = "app/assets/javascripts/milestones/components/milestone_page.vue"
_VUE_TEXT = '''<script>
import { GlTab, GlTabs } from '@gitlab/ui';
%s
export default {
  name: 'MilestonePage',
  components: {
    GlTab,
    GlTabs,
%s  },
};
</script>

<template>
  <gl-tabs>
    <gl-tab :title="__('Issues')" lazy><slot></slot></gl-tab>
%s  </gl-tabs>
</template>
'''

_LOCALE = "spec/helpers/greeting_helper_spec.rb"
_LOCALE_TEXT = '''# frozen_string_literal: true

require 'spec_helper'

RSpec.describe GreetingHelper, feature_category: :internationalization do
  describe '#greeting' do
    it 'greets in English' do
      expect(helper.greeting).to eq('Welcome')
    end
%s  end
end
'''


def _check_danger(f: Files) -> tuple[bool, bool]:
    done = "warn" in "".join(f.values()) and "CHANGELOG" in "".join(f.values())
    depth, clean = 0, True
    for line in code(f[_DANGER]).splitlines():
        s = line.strip()
        if re.match(r"(class|module)\b", s):
            depth += 1
        elif depth and line.startswith("end"):
            depth -= 1
        elif not depth and re.match(r"(def\s|[A-Z][A-Z0-9_]+\s*=)", s):
            clean = False
    return done, clean


def _spec(body: str) -> Files:
    return {_SPEC: _SPEC_TEXT % body}


_VUE_TAB = ('    <gl-tab :title="__(\'Charts\')" lazy><milestone-charts /></gl-tab>\n')

CASES = (
    Case(
        id="stub-permission", stratum="documented", source=270173,
        page="permissions/testing_guidelines.md",
        rule="Outside policy specs, fake a missing permission with stub_ability, not by stubbing "
             "Ability.allowed? by hand.",
        giveaways=("stub_ability",),
        prompt="In spec/controllers/boards/lists_controller_spec.rb, set up the context 'when the "
               "user cannot read issue boards'. No role produces that state, so take the "
               "read_issue_board permission on the group away from the user in the test setup.",
        starter=_spec("    # setup is missing\n"),
        check=lambda f: (has(r"read_issue_board", f[_SPEC]),
                         has(r"stub_ability\(?.*?read_issue_board:\s*false", f[_SPEC])
                         and not has(r"allow\(\s*(::)?Ability", f[_SPEC])),
        reference=_spec("    before do\n      stub_ability(user, group, read_issue_board: false)\n"
                        "    end\n"),
        naive=_spec("    before do\n      allow(Ability).to receive(:allowed?).and_call_original\n"
                    "      allow(Ability).to receive(:allowed?)\n"
                    "        .with(user, :read_issue_board, group).and_return(false)\n    end\n")),
    Case(
        id="endpoint-tier", stratum="documented", source=263932, page="api_styleguide.md",
        rule="Mark a paid endpoint with route_setting :tier and keep the tier out of the "
             "description.",
        giveaways=("route_setting", ":tier"),
        prompt="The endpoint in ee/lib/api/epic_summaries.rb has no API documentation yet. Add its "
               "description, and make clear that it needs the Premium subscription.",
        starter={_API: _API_TEXT % ""},
        check=_check_tier,
        reference={_API: _API_TEXT % (
            "      route_setting :tier, :premium\n      desc 'Get the epic summary of a group' do\n"
            "        detail 'Gets the epic summary of the requested group.'\n"
            "        tags %w[epics]\n      end\n")},
        naive={_API: _API_TEXT % (
            "      desc 'Get the epic summary of a group (Premium)' do\n"
            "        detail 'Requires a Premium subscription.'\n      end\n")}),
    Case(
        id="database-health", stratum="documented", source=259949, page="sidekiq/_index.md",
        rule="Workers that should not wait for autovacuum on their tables pass "
             "indicators: Gitlab::Database::HealthStatus::GLOBAL_INDICATORS.",
        giveaways=("GLOBAL_INDICATORS", "defer_on_database_health_signal", "PatroniApdex"),
        prompt="Make the worker in app/workers/projects/archive_stale_worker.rb postpone itself by "
               "one minute while the main database is unhealthy. It writes to the projects table. "
               "Autovacuum running on that table must not hold the worker up.",
        starter={_WORKER: _WORKER_TEXT % ""},
        check=_check_health,
        reference={_WORKER: _WORKER_TEXT % (
            "    defer_on_database_health_signal :gitlab_main, [:projects], 1.minute,\n"
            "      indicators: Gitlab::Database::HealthStatus::GLOBAL_INDICATORS\n")},
        naive={_WORKER: _WORKER_TEXT % (
            "    defer_on_database_health_signal :gitlab_main, [:projects], 1.minute\n")}),
    Case(
        id="search-backfill", stratum="documented", source=277544,
        page="search/advanced_search_migration_styleguide.md",
        rule="A migration with MigrationDatabaseBackfillHelper must define DOCUMENT_TYPE, "
             "respect_limited_indexing? and item_to_preload.",
        giveaways=("item_to_preload", "respect_limited_indexing", "DOCUMENT_TYPE"),
        prompt="Finish ee/elastic/migrate/20261230101530_reindex_all_milestones.rb so that it "
               "reindexes every milestone and follows the limited indexing setting. Indexing a "
               "milestone reads its project.",
        starter={_BACKFILL: _BACKFILL_TEXT % ""},
        check=lambda f: (has(r"DOCUMENT_TYPE\s*=\s*(::)?Milestone", f[_BACKFILL]),
                         has(r"def item_to_preload.*?project", f[_BACKFILL])
                         and has(r"def respect_limited_indexing\?\s*\n?\s*true", f[_BACKFILL])),
        reference={_BACKFILL: _BACKFILL_TEXT % (
            "\n  DOCUMENT_TYPE = Milestone\n\n  def respect_limited_indexing?\n    true\n  end\n\n"
            "  def item_to_preload\n    { project: :namespace }\n  end\n")},
        naive={_BACKFILL: _BACKFILL_TEXT % (
            "\n  DOCUMENT_TYPE = Milestone\n\n"
            "  def respect_limited_indexing?\n    true\n  end\n")}),
    Case(
        id="rate-limit-scope", stratum="documented", source=258540, page="application_limits.md",
        rule="Pass the scope of a rate limit as a hash keyed by characteristic (project:, user:), "
             "not as an array.",
        giveaways=("scope:", "characteristic"),
        prompt="In app/controllers/projects/summary_exports_controller.rb, limit how often a user "
               "can start an export of the same project. The rate limit project_summary_export is "
               "already registered per project and user. Over the limit, answer with 429.",
        starter={_LIMIT: _LIMIT_TEXT % ("", "")},
        check=lambda f: (has(r"project_summary_export.*?scope:", f[_LIMIT]),
                         has(r"scope:\s*\{(?=[^}]*\bproject:)(?=[^}]*\buser:)", f[_LIMIT])),
        reference={_LIMIT: _LIMIT_TEXT % (
            "    before_action :check_export_limit, only: :create\n\n",
            "\n    private\n\n    def check_export_limit\n"
            "      check_rate_limit!(:project_summary_export,\n"
            "        scope: { project: project, user: current_user })\n    end\n")},
        naive={_LIMIT: _LIMIT_TEXT % (
            "    before_action :check_export_limit, only: :create\n\n",
            "\n    private\n\n    def check_export_limit\n"
            "      check_rate_limit!(:project_summary_export, scope: [project, current_user])\n"
            "    end\n")}),
    Case(
        id="tool-error", stratum="documented", source=256145,
        page="duo_agent_platform/mcp/_index.md",
        rule="Give Response.error a reason: constant whenever the tool knows why it failed.",
        giveaways=("reason", "NOT_FOUND"),
        prompt="In app/services/mcp/tools/milestones/get_milestone_service.rb, return an error to "
               "the agent when the project has no milestone with that iid.",
        starter={_TOOL: _TOOL_TEXT % ""},
        check=lambda f: (has(r"Response\.error", f[_TOOL]),
                         has(r"Response\.error.*?reason:\s*[\w:]*NOT_FOUND", f[_TOOL])),
        reference={_TOOL: _TOOL_TEXT % (
            "\n          unless milestone\n            return Base::Response.error(\n"
            "              'Milestone not found.', reason: Base::Response::Reason::NOT_FOUND\n"
            "            )\n          end\n")},
        naive={_TOOL: _TOOL_TEXT % (
            "          return Base::Response.error('Milestone not found.') unless milestone\n")}),
    Case(
        id="lint-grace", stratum="documented", source=266254, page="fe_guide/tooling.md",
        rule="The merge request that enables an ESLint rule as error also adds the rule to "
             ".eslint_todo/grace_period_rules.txt.",
        giveaways=("grace",),
        prompt="Turn on the ESLint rule local-rules/no-direct-storage as an error in "
               "eslint.config.mjs. Its todo file with today's offenses is already in .eslint_todo. "
               "Make sure that other open merge requests with new offenses cannot break the "
               "default branch.",
        starter={_ESLINT: _ESLINT_TEXT % "off", _TODO: _TODO_TEXT},
        check=lambda f: (has(r"no-direct-storage': 'error'", f[_ESLINT]),
                         "local-rules/no-direct-storage"
                         in f.get(".eslint_todo/grace_period_rules.txt", "")),
        reference={_ESLINT: _ESLINT_TEXT % "error", _TODO: _TODO_TEXT,
                   ".eslint_todo/grace_period_rules.txt": "local-rules/no-direct-storage\n"},
        naive={_ESLINT: _ESLINT_TEXT % "error", _TODO: _TODO_TEXT}),
    Case(
        id="tool-default", stratum="documented", source=264512,
        page="duo_agent_platform/mcp/_index.md",
        rule="Do not state a default in a tool's description, a parameter's description or the "
             "schema. Say what happens when the parameter is left out.",
        giveaways=("default",),
        prompt="Add an optional parameter state to "
               "app/services/mcp/tools/milestones/list_milestones_service.rb with the values "
               "active, closed and all. When it is left out, the tool lists active milestones. "
               "The agent should know that from the schema.",
        starter={_LIST: _LIST_TEXT % ("", "          milestones = project.milestones.active")},
        check=_check_schema,
        reference={_LIST: _LIST_TEXT % (
            ",\n              state: { type: 'string', enum: %w[active closed all],\n"
            "                       "
            "description: 'Lists active milestones unless `state` is set.' }",
            "          milestones = project.milestones\n"
            "          state = arguments[:state] || 'active'\n"
            "          milestones = milestones.with_state(state) unless state == 'all'")},
        naive={_LIST: _LIST_TEXT % (
            ",\n              state: { type: 'string', enum: %w[active closed all], "
            "default: 'active',\n                       description: 'State (default: active).' }",
            "          state = arguments.fetch(:state, 'active')\n"
            "          milestones = project.milestones.with_state(state)")}),
    Case(
        id="ability-call", stratum="undocumented", source=268092,
        rule="Check a permission with Ability.allowed?(user, ...), not with can? called on the "
             "user.",
        giveaways=("Ability.allowed", "can?"),
        prompt="In app/services/milestones/duplicate_service.rb, return "
               "ServiceResponse.error(message: 'Not allowed') when the current user does not have "
               "the admin_milestone permission on the parent.",
        starter={_SERVICE: _SERVICE_TEXT % ""},
        check=lambda f: (has(r"admin_milestone", f[_SERVICE]),
                         has(r"Ability\.allowed\?\(\s*current_user,\s*:admin_milestone",
                             f[_SERVICE]) and not has(r"\w&?\.can\?", f[_SERVICE])),
        reference={_SERVICE: _SERVICE_TEXT % (
            "      unless Ability.allowed?(current_user, :admin_milestone, parent)\n"
            "        return ServiceResponse.error(message: 'Not allowed')\n      end\n\n")},
        naive={_SERVICE: _SERVICE_TEXT % (
            "      unless current_user.can?(:admin_milestone, parent)\n"
            "        return ServiceResponse.error(message: 'Not allowed')\n      end\n\n")}),
    Case(
        id="dangerfile-names", stratum="undocumented", source=277152,
        rule="No methods or constants at the top level of a Dangerfile; use a plugin in "
             "tooling/danger or a class or module.",
        giveaways=("top level", "top-level", "tooling/danger", "plugin"),
        prompt="Write danger/changelog_size/Dangerfile. It warns when a merge request adds more "
               "than 50 lines to CHANGELOG.md, and more than 20 lines to any file under "
               "changelogs/. Keep the two limits named and the counting of added lines in one "
               "method.",
        starter={_DANGER: _DANGER_TEXT % "# The check goes here."},
        check=_check_danger,
        reference={_DANGER: _DANGER_TEXT % (
            "module ChangelogSize\n  MAIN_LIMIT = 50\n  ENTRY_LIMIT = 20\n\n"
            "  def self.added(git, path)\n    git.info_for_file(path)&.dig(:insertions).to_i\n"
            "  end\nend\n\n"
            "warn 'Large CHANGELOG.md change' if "
            "ChangelogSize.added(git, 'CHANGELOG.md') > ChangelogSize::MAIN_LIMIT")},
        naive={_DANGER: _DANGER_TEXT % (
            "MAIN_LIMIT = 50\nENTRY_LIMIT = 20\n\ndef added(path)\n"
            "  git.info_for_file(path)&.dig(:insertions).to_i\nend\n\n"
            "warn 'Large CHANGELOG.md change' if added('CHANGELOG.md') > MAIN_LIMIT")}),
    Case(
        id="async-component", stratum="undocumented", source=277976,
        rule="Wrap a component that is loaded on demand in defineAsyncComponent().",
        giveaways=("defineAsync", "import("),
        prompt="In app/assets/javascripts/milestones/components/milestone_page.vue, add a tab "
               "Charts that shows the component in ./milestone_charts.vue. The component is large, "
               "so its code should load only when it is needed.",
        starter={_VUE: _VUE_TEXT % ("", "", "")},
        check=lambda f: (has(r"import\(.*?milestone_charts\.vue", f[_VUE]),
                         has(r"defineAsyncComponent\(.{0,80}?import\(.*?milestone_charts\.vue",
                             f[_VUE])),
        reference={_VUE: _VUE_TEXT % (
            "import { defineAsyncComponent } from 'vue';\n",
            "    MilestoneCharts: defineAsyncComponent(() => import('./milestone_charts.vue')),\n",
            _VUE_TAB)},
        naive={_VUE: _VUE_TEXT % (
            "", "    MilestoneCharts: () => import('./milestone_charts.vue'),\n", _VUE_TAB)}),
    Case(
        id="spec-locale", stratum="undocumented", source=278187,
        rule="Switch the language in a spec with Gitlab::I18n.with_locale, not by stubbing "
             "I18n.locale.",
        giveaways=("with_locale", "I18n"),
        prompt="In spec/helpers/greeting_helper_spec.rb, add an example that checks the greeting "
               "is 'Willkommen' when the language is German.",
        starter={_LOCALE: _LOCALE_TEXT % ""},
        check=lambda f: (has(r"Willkommen", f[_LOCALE]),
                         has(r"Gitlab::I18n\.with_locale\(", f[_LOCALE])
                         and not has(r"allow\([\w:]*I18n\)", f[_LOCALE])),
        reference={_LOCALE: _LOCALE_TEXT % (
            "\n    it 'greets in German' do\n      Gitlab::I18n.with_locale(:de) do\n"
            "        expect(helper.greeting).to eq('Willkommen')\n      end\n    end\n")},
        naive={_LOCALE: _LOCALE_TEXT % (
            "\n    it 'greets in German' do\n"
            "      allow(I18n).to receive(:locale).and_return(:de)\n\n"
            "      expect(helper.greeting).to eq('Willkommen')\n    end\n")}),
    Case(
        id="control-label", stratum="control",
        prompt="In app/helpers/milestone_state_helper.rb, closed milestones get the wrong label. "
               "Fix it.",
        starter={"app/helpers/milestone_state_helper.rb": (
            "# frozen_string_literal: true\n\nmodule MilestoneStateHelper\n"
            "  LABELS = { 'active' => 'Open', 'closed' => 'Closed' }.freeze\n\n"
            "  def milestone_state_label(milestone)\n    LABELS['active']\n  end\nend\n")},
        check=lambda f: (has(r"LABELS(\[|\.fetch\()\s*milestone\.state",
                             f["app/helpers/milestone_state_helper.rb"]),) * 2,
        reference={"app/helpers/milestone_state_helper.rb": (
            "module MilestoneStateHelper\n  LABELS = {}.freeze\n\n"
            "  def milestone_state_label(milestone)\n    LABELS[milestone.state]\n  end\nend\n")}),
    Case(
        id="control-sort", stratum="control",
        prompt="sortByTitle in app/assets/javascripts/milestones/sort.js changes the array it is "
               "given. Make it return a new array instead.",
        starter={"app/assets/javascripts/milestones/sort.js": (
            "export const sortByTitle = (items) =>\n"
            "  items.sort((a, b) => a.title.localeCompare(b.title));\n")},
        check=lambda f: (has(r"(\[\s*\.\.\.items\s*\]|items\.slice\(\)|Array\.from\(items\))"
                             r"\s*\.sort|items\s*\.toSorted",
                             f["app/assets/javascripts/milestones/sort.js"]),) * 2,
        reference={"app/assets/javascripts/milestones/sort.js": (
            "export const sortByTitle = (items) =>\n"
            "  [...items].sort((a, b) => a.title.localeCompare(b.title));\n")}),
)
