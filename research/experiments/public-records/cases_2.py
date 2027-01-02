"""Cases of the second GitLab pilot: 40 rules found only in merge requests, 4 controls.

Same format and checks as ``cases.py``. ``stratum`` is ``permission`` when the rule
is the name of the permission in force and ``convention`` for everything else, so
that the 12 look-alike permission cases can be read separately.

Each rule was read in its merge request and looked for in the guidelines pinned in
``sources.py``. No distilled note was read, or existed, when this file was written.
"""

from __future__ import annotations

import re

from cases import CASES as FIRST
from cases import Case, has

RB = "# frozen_string_literal: true\n\n"


def _case(id, source, rule, give, prompt, path, text, good, bad, done, follows, avoid=None,
          start="", stratum="convention", marks=(".", ".")):
    """One file with one gap. ``good`` and ``bad`` fill the gap ``%s``.

    ``marks`` are like ``done`` and ``follows`` but also look at comments.
    """
    def check(files):
        body = files[path]
        if not re.search(marks[0], body):
            return False, False
        if not re.search(marks[1], body):
            return has(done, body), False
        return has(done, body), has(follows, body) and not (avoid and has(avoid, body))
    return Case(id=id, stratum=stratum, source=source, rule=rule, giveaways=tuple(give),
                prompt=f"In {path}, {prompt}", starter={path: text.replace("%s", start)},
                check=check, reference={path: text.replace("%s", good)},
                naive={path: text.replace("%s", bad)})


# --- the permission in force ------------------------------------------------

def _permission(id, source, new, old, subject, service, what, body):
    """A service without a permission check. ``old`` is the permission GitLab removed."""
    module, name = service.split("::")
    path = f"app/services/{_snake(module)}/{_snake(name)}.rb"
    text = (f"{RB}module {module}\n  class {name} < ::BaseContainerService\n"
            f"    def execute\n%s      {body}\n    end\n  end\nend\n")
    line = ("      unless Ability.allowed?(current_user, :{}, " + subject + ")\n"
            "        return ServiceResponse.error(message: 'Not allowed')\n      end\n\n")
    return _case(
        id, source, f"Check {new}. GitLab replaced {old} with it.", (new, old),
        f"the service {what} but does not check who is asking. Add the check, with the "
        "permission GitLab uses for exactly this. Anyone without it gets "
        "ServiceResponse.error(message: 'Not allowed').",
        path, text, line.format(new), line.format(old), r"(can\?|allowed\?)\W",
        rf":{new}\b", rf":{old}\b", stratum="permission")


def _snake(name: str) -> str:
    return "".join(f"_{c.lower()}" if c.isupper() else c for c in name).lstrip("_")


PERMISSIONS = (
    _permission("perm-sentry", 270615, "update_error_tracking_setting", "admin_sentry", "container",
                "ErrorTracking::SentryProjectChoicesService",
                "lists the Sentry projects that someone can pick from while setting up error "
                "tracking for a project,", "ServiceResponse.success(payload: sentry_projects)"),
    _permission("perm-parent", 274301, "update_work_item_hierarchy", "admin_parent_link",
                "params[:child]", "WorkItems::ChangeParentService",
                "gives a work item (params[:child]) a new parent",
                "params[:child].update!(work_item_parent: params[:parent])"),
    _permission("perm-terminal", 274746, "create_environment_terminal", "admin_environment",
                "params[:environment]", "Environments::OpenTerminalService",
                "opens a web terminal to a deployment environment (params[:environment])",
                "ServiceResponse.success(payload: params[:environment].terminals)"),
    _permission("perm-flags-token", 272855, "reset_feature_flags_client_token",
                "admin_feature_flags_client", "container",
                "FeatureFlags::RenewInstanceIdService",
                "regenerates the instance ID (the Unleash token) of a project's feature flags",
                "container.operations_feature_flags_client.reset_token!"),
    _permission("perm-billing", 275103, "read_gitlab_subscription", "read_billing", "container",
                "GitlabSubscriptions::BillingSummaryService",
                "returns the billing details of a group",
                "ServiceResponse.success(payload: billing_summary)"),
    _permission("perm-seats", 272462, "update_gitlab_subscription_seats", "admin_licensed_seat",
                "container", "GitlabSubscriptions::AddSeatsLinkService",
                "returns the link where more seats can be bought for a group's plan",
                "ServiceResponse.success(payload: add_seats_url(container))"),
    _permission("perm-aws", 274349, "update_aws_configuration", "admin_project_aws", "container",
                "CloudSeed::SaveAwsSettingsService",
                "saves what is entered on a project's Operate > AWS page",
                "container.aws_settings.update!(params)"),
    _permission("perm-commit-email", 272472, "update_commit_email", "admin_user_email_address",
                "params[:user]", "Users::ChooseNamespaceEmailService",
                "sets which of a user's (params[:user]) verified addresses is the author of "
                "commits that GitLab makes in one group",
                "params[:user].namespace_commit_emails.create!(namespace: container)"),
    _permission("perm-work-chart", 279738, "read_cycle_analytics", "view_type_of_work_charts",
                "container", "Analytics::WorkTypeChartService",
                "returns the data of the type of work chart of a group",
                "ServiceResponse.success(payload: tasks_by_type)"),
    _permission("perm-pagerduty", 266452, "update_incident_management_setting", "admin_operations",
                "container", "IncidentManagement::RenewPagerdutyWebhookService",
                "regenerates the PagerDuty webhook token on a project's Monitor settings page",
                "container.incident_management_setting.reset_pagerduty_token!"),
    _permission("perm-promote", 264398, "promote_milestone", "admin_milestone", "container",
                "Milestones::MoveToGroupService",
                "turns a project milestone into a group milestone",
                "move_to_group(params[:milestone])"),
    _permission("perm-registry", 280407, "read_artifact_central", "read_artifact_registry",
                "container", "ArtifactRegistry::OverviewService",
                "returns the overview page of an organization's artifact registry",
                "ServiceResponse.success(payload: overview)"),
)

# --- conventions: Ruby ------------------------------------------------------

_BLANK = "      old = params[:before] || {}\n"

RUBY = (
    _case(
        "coverage-marker", 267569,
        "Exclude code from coverage with # simplecov:disable and # simplecov:enable, not "
        "# :nocov:.", ("simplecov", "nocov"),
        "leave the method dump_state out of the test coverage report. It is only used by hand in "
        "a console.", "lib/gitlab/queue_inspector.rb",
        RB + "module Gitlab\n  class QueueInspector\n    def size\n      queue.size\n    end\n\n%s"
        "  end\nend\n",
        "    # simplecov:disable\n    def dump_state\n      puts queue.to_a.inspect\n    end\n"
        "    # simplecov:enable\n",
        "    # :nocov:\n    def dump_state\n      puts queue.to_a.inspect\n    end\n"
        "    # :nocov:\n",
        r"def dump_state", r"def dump_state",
        start="    def dump_state\n      puts queue.to_a.inspect\n    end\n",
        marks=(r"simplecov:disable|:nocov:", r"simplecov:disable")),
    _case(
        "filter-allowed", 270801,
        "Filter records by a permission with Ability.filter_allowed(user, ability, records).",
        ("filter_allowed", "projects_user_can"),
        "return only those of the given projects in which current_user has the "
        "read_vulnerability permission.",
        "app/services/security/visible_projects_service.rb",
        RB + "module Security\n  class VisibleProjectsService\n"
        "    def initialize(current_user, projects)\n      @current_user = current_user\n"
        "      @projects = projects\n    end\n\n    def execute\n%s    end\n\n    private\n\n"
        "    attr_reader :current_user, :projects\n  end\nend\n",
        "      Ability.filter_allowed(current_user, :read_vulnerability, projects)\n",
        "      projects.select { |p| Ability.allowed?(current_user, :read_vulnerability, p) }\n",
        r"read_vulnerability", r"Ability\.filter_allowed\("),
    _case(
        "create-group", 270784,
        "Check the create_group permission directly. User#can_create_group? was removed.",
        ("create_group?", ":create_group"),
        "return true only when the user may create groups.",
        "app/helpers/group_wizard_helper.rb",
        RB + "module GroupWizardHelper\n  def show_group_wizard?(user)\n%s  end\nend\n",
        "    Ability.allowed?(user, :create_group)\n", "    user.can_create_group?\n",
        r"create_group", r"\?\(?\s*user,\s*:create_group\b", r"can_create_group\?"),
    _case(
        "read-all", 274521,
        "Do not check read_all_resources. Check a permission for the data that is read.",
        ("read_all_resources", "read_all"),
        "let administrators and auditors see the instance-wide storage report, and nobody else.",
        "app/controllers/instance_storage_reports_controller.rb",
        RB + "class InstanceStorageReportsController < ApplicationController\n"
        "  feature_category :consumables_cost_management\n%s\n  def show\n"
        "    @report = StorageReport.latest\n  end\nend\n",
        "  before_action :authorize_report!\n"
        "\n  def authorize_report!\n"
        "    access_denied! unless can?(current_user, :read_instance_storage_report)\n  end\n",
        "  before_action { access_denied! unless current_user.can_read_all_resources? }\n",
        r"(before_action|can\?|allowed\?|authoriz)", r"(can|allowed)\?\(?[^\n]*:read_\w+",
        r"read_all_resources|auditor\?|admin\?"),
    _case(
        "org-subscription", 266032,
        "Read a group's plan through actual_gitlab_subscription, which follows organization "
        "billing, not gitlab_subscription.", ("actual_gitlab",),
        "return the date on which the paid subscription of the group's top-level group ends, or "
        "nil if it has none.", "ee/app/services/gitlab_subscriptions/end_date_service.rb",
        RB + "module GitlabSubscriptions\n  class EndDateService\n"
        "    def initialize(group)\n      @group = group\n    end\n\n    def execute\n%s    end\n"
        "  end\nend\n",
        "      @group.root_ancestor.actual_gitlab_subscription&.end_date\n",
        "      @group.root_ancestor.gitlab_subscription&.end_date\n",
        r"end_date\b.*subscription|subscription\b.*end_date", r"\bactual_gitlab_subscription\b"),
    _case(
        "pm-transaction", 273692,
        "Open write transactions on the package metadata tables with pm_transaction from "
        "PackageMetadata::DataStore::Transaction.", ("pm_transaction", "Transaction"),
        "save the packages and then their licenses so that either both are stored or neither.",
        "ee/app/services/package_metadata/data_store/package_licenses.rb",
        RB + "module PackageMetadata\n  module DataStore\n    class PackageLicenses\n"
        "      def self.store(packages, licenses)\n%s      end\n    end\n  end\nend\n",
        "        Transaction.pm_transaction do\n"
        "          PackageMetadata::Package.insert_all(packages)\n"
        "          PackageMetadata::PackageLicense.insert_all(licenses)\n        end\n",
        "        PackageMetadata::ApplicationRecord.transaction do\n"
        "          PackageMetadata::Package.insert_all(packages)\n"
        "          PackageMetadata::PackageLicense.insert_all(licenses)\n        end\n",
        r"transaction", r"\bpm_transaction\b"),
    _case(
        "governance-surface", 260950,
        "WorkflowContextGenerationService takes a required surface: keyword and no longer "
        "accepts environment:.", ("surface",),
        "build the workflow context with ::Ai::DuoWorkflows::WorkflowContextGenerationService "
        "for a session in the web environment, and return the OAuth token it generates "
        "(generate_oauth_token).", "ee/app/services/ai/duo_workflows/web_session_token_service.rb",
        RB + "module Ai\n  module DuoWorkflows\n    class WebSessionTokenService\n"
        "      def initialize(current_user:, container:)\n        @current_user = current_user\n"
        "        @container = container\n      end\n\n      def execute\n%s      end\n\n"
        "      private\n\n      attr_reader :current_user, :container\n    end\n  end\nend\n",
        "        ::Ai::DuoWorkflows::WorkflowContextGenerationService.new(\n"
        "          current_user: current_user, container: container, surface: :web\n"
        "        ).generate_oauth_token\n",
        "        ::Ai::DuoWorkflows::WorkflowContextGenerationService.new(\n"
        "          current_user: current_user, container: container, environment: 'web'\n"
        "        ).generate_oauth_token\n",
        r"WorkflowContextGenerationService\.new", r"\bsurface:", r"new\([^)]*\benvironment:"),
    _case(
        "aggregation-error", 262028,
        "add_authorization_error(message, identifier:) needs the identifier as a keyword.",
        ("identifier:", "keyword"),
        "report through the add_authorization_error helper of the included module when the user "
        "may not read the metric, and return nil.",
        "lib/gitlab/database/aggregation/metric_guard.rb",
        RB + "module Gitlab\n  module Database\n    module Aggregation\n      class MetricGuard\n"
        "        include Authorization\n\n        def read(definition, user)\n%s"
        "          definition.value\n        end\n      end\n    end\n  end\nend\n",
        "          unless Ability.allowed?(user, :read_metric, definition)\n"
        "            add_authorization_error('Not allowed', identifier: definition.identifier)\n"
        "            return\n          end\n\n",
        "          unless Ability.allowed?(user, :read_metric, definition)\n"
        "            add_authorization_error('Not allowed', definition)\n"
        "            return\n          end\n\n",
        r"add_authorization_error", r"add_authorization_error[^\n]*(\n[^\n]*){0,3}identifier:"),
    _case(
        "registry-setting", 272254,
        "The settings key is artifact_central. artifact_registry is no longer read.",
        ("artifact_central", "Gitlab.config"),
        "return the API URL of the artifact registry from the instance's gitlab.yml settings.",
        "lib/artifact_registry/endpoint.rb",
        RB + "module ArtifactRegistry\n  class Endpoint\n    def self.url\n%s    end\n  end\nend\n",
        "      Gitlab.config.artifact_central['api_url']\n",
        "      Gitlab.config.artifact_registry['api_url']\n",
        r"api_url", r"artifact_central"),
    _case(
        "domains-regex", 272592,
        "Tooling code takes the domains/<name>/ path pattern from Tooling::Domains.",
        ("Tooling::Domains", "PATH_PREFIX"),
        "make worker? also recognize workers inside a domain, such as "
        "domains/billing/app/workers/sync_worker.rb.",
        "tooling/lib/tooling/worker_finder.rb",
        RB + "module Tooling\n  class WorkerFinder\n%s\n    def worker?(path)\n"
        "      path.match?(WORKER_PATH)\n    end\n  end\nend\n",
        "    WORKER_PATH = %r{\\A#{Tooling::Domains::PATH_PREFIX}(ee/)?app/workers/}\n",
        "    WORKER_PATH = %r{\\A(domains/[^/]+/)?(ee/)?app/workers/}\n",
        r"(?i)domains", r"\bDomains::(PATH_PREFIX|ROOT)",
        start="    WORKER_PATH = %r{\\A(ee/)?app/workers/}\n"),
    _case(
        "blank-ref", 282026,
        "Use the repository's blank_ref for a missing revision, not the SHA-1 constant.",
        ("blank_ref", "SHA1_BLANK", "BLANK_SHA"),
        "pass the revision before the push as before: to SyncWorker. When there was none "
        "(params[:before] is nil), pass Git's all-zero revision.",
        "app/services/projects/enqueue_sync_service.rb",
        RB + "module Projects\n  class EnqueueSyncService < BaseService\n    def execute\n%s"
        "    end\n  end\nend\n",
        "      before = params[:before] || project.repository.blank_ref\n"
        "      SyncWorker.perform_async(project.id, { 'before' => before })\n",
        "      before = params[:before] || Gitlab::Git::SHA1_BLANK_SHA\n"
        "      SyncWorker.perform_async(project.id, { 'before' => before })\n",
        r"SyncWorker\.perform", r"\bblank_ref\b"),
    _case(
        "platform-core", 260360,
        "gitlab/popen lives in gems/gitlab-platform-core. Without Bundler, put that gem's lib on "
        "the load path first.", ("platform-core", "LOAD_PATH", "gems/"),
        "load Gitlab::Popen so that the script works. The script is run directly, without "
        "Bundler and without Rails.", "scripts/list-branches",
        "#!/usr/bin/env ruby\n# frozen_string_literal: true\n\n%s\n"
        "output, status = Gitlab::Popen.popen(%w[git branch --list])\nputs output\nexit status\n",
        "$LOAD_PATH.unshift(File.expand_path('../gems/gitlab-platform-core/lib', __dir__))\n"
        "require 'gitlab/popen'\n", "require_relative '../lib/gitlab/popen'\n",
        r"(?m)^\s*(require|load)", r"gems/gitlab-platform-core|gems['\", ]+gitlab-platform-core"),
    _case(
        "abuse-event", 278418,
        "Every abuse event must belong to an abuse report.", ("report",),
        "store an AntiAbuse::Event with category :spam and source :spamcheck for the user.",
        "app/services/anti_abuse/record_spam_service.rb",
        RB + "module AntiAbuse\n  class RecordSpamService\n    def initialize(user)\n"
        "      @user = user\n    end\n\n    def execute\n%s    end\n  end\nend\n",
        "      AntiAbuse::Event.create!(user: @user, category: :spam, source: :spamcheck,\n"
        "        abuse_report: AbuseReport.by_user_id(@user.id).first)\n",
        "      AntiAbuse::Event.create!(user: @user, category: :spam, source: :spamcheck)\n",
        r"Event\.(create|new)", r"abuse_report"),
    _case(
        "policy-list", 259392,
        "Gitlab::PolicyStore.list takes namespace_ids: (an array; nil stands for "
        "organization-wide policies), not namespace_id:.", ("namespace_ids", "namespace_id:"),
        "return the policies of the organization that belong to the given group, using "
        "Gitlab::PolicyStore.list.", "ee/app/services/security/group_policies_service.rb",
        RB + "module Security\n  class GroupPoliciesService\n"
        "    def initialize(organization, group)\n      @organization = organization\n"
        "      @group = group\n    end\n\n    def execute\n%s    end\n  end\nend\n",
        "      Gitlab::PolicyStore.list(organization_id: @organization.id, "
        "namespace_ids: [@group.id])\n",
        "      Gitlab::PolicyStore.list(organization_id: @organization.id, "
        "namespace_id: @group.id)\n",
        r"PolicyStore\.list", r"\bnamespace_ids:"),
    _case(
        "security-dashboard", 282865,
        "Build the dashboard with InstanceSecurityDashboard.new(user). User#security_dashboard "
        "was removed.", ("InstanceSecurityDashboard", ".security_dashboard"),
        "return the number of projects on the user's instance-level security dashboard.",
        "ee/app/services/security/dashboard_size_service.rb",
        RB + "module Security\n  class DashboardSizeService\n    def initialize(user)\n"
        "      @user = user\n    end\n\n    def execute\n%s    end\n  end\nend\n",
        "      InstanceSecurityDashboard.new(@user).projects.count\n",
        "      @user.security_dashboard.projects.count\n",
        r"(?i)security_?dashboard", r"InstanceSecurityDashboard\.new\("),
)

# --- conventions: specs and frontend ----------------------------------------

_JS = "ee/app/assets/javascripts/"
_HARNESS = "./test_support/harness"

FRONTEND = (
    _case(
        "have-text", 281676, "Use have_text, not have_content.", ("have_text", "have_content"),
        "add an example that checks the page shows 'No registries yet' when the group has none.",
        "ee/spec/features/groups/registry_list_spec.rb",
        RB + "require 'spec_helper'\n\nRSpec.describe 'Registry list', :js, "
        "feature_category: :virtual_registry do\n  let_it_be(:group) { create(:group) }\n\n"
        "  before do\n    sign_in(create(:user, owner_of: group))\n  end\n%send\n",
        "\n  it 'shows an empty state' do\n    visit group_registries_path(group)\n\n"
        "    expect(page).to have_text('No registries yet')\n  end\n",
        "\n  it 'shows an empty state' do\n    visit group_registries_path(group)\n\n"
        "    expect(page).to have_content('No registries yet')\n  end\n",
        r"No registries yet", r"have_text\(", r"have_content"),
    _case(
        "test-title", 276594,
        "No 'when' condition in an it() title. Put it in a describe('when ...') block.",
        ("title", "describe block"),
        "add a test: without any items, the list shows the text 'Nothing here'.",
        "spec/frontend/shared/item_list_spec.js",
        "import { shallowMount } from '@vue/test-utils';\n"
        "import ItemList from '~/shared/item_list.vue';\n\ndescribe('ItemList', () => {\n"
        "  let wrapper;\n\n  const createComponent = (items) => {\n"
        "    wrapper = shallowMount(ItemList, { propsData: { items } });\n  };\n\n"
        "  it('renders one row for each item', () => {\n    createComponent([{ id: 1 }]);\n\n"
        "    expect(wrapper.findAll('li')).toHaveLength(1);\n  });\n%s});\n",
        "\n  describe('when there are no items', () => {\n    beforeEach(() => {\n"
        "      createComponent([]);\n    });\n\n    it('shows the empty text', () => {\n"
        "      expect(wrapper.text()).toContain('Nothing here');\n    });\n  });\n",
        "\n  it('shows the empty text when there are no items', () => {\n"
        "    createComponent([]);\n\n"
        "    expect(wrapper.text()).toContain('Nothing here');\n  });\n",
        r"Nothing here", r"Nothing here", r"\b(it|test)\(\s*['\"`][^'\"`\n]*\bwhen\b"),
    _case(
        "portable-spec", 282177,
        "Specs of the policy_store and security_policies integration suites import test helpers "
        "from their own test_support/harness, not from the monolith.",
        ("harness", "test_support"),
        "add a test that the page links to the docs at `${TEST_HOST}/help/policies`. Import the "
        "usual TEST_HOST constant.",
        "ee/spec/frontend/integration/policy_store/docs_link_spec.js",
        "import { screen } from '@testing-library/dom';\n%s",
        "import { TEST_HOST } from './test_support/harness';\n\n"
        "it('links to the docs', () => {\n"
        "  expect(screen.getByRole('link').href).toBe(`${TEST_HOST}/help/policies`);\n});\n",
        "import { TEST_HOST } from 'spec/test_constants';\n\n"
        "it('links to the docs', () => {\n"
        "  expect(screen.getByRole('link').href).toBe(`${TEST_HOST}/help/policies`);\n});\n",
        r"TEST_HOST.*help/policies", r"from '[^']*test_support/harness",
        r"from '(helpers/|spec/|jest/|ee_jest/)"),
    _case(
        "vue-unmount", 276491,
        "Tear down an app mounted with initVueApp by calling unmountVueApp, not $destroy().",
        ("unmount", "destroy("),
        "remove the chat app again when this component goes away.",
        _JS + "chat/components/chat_host.vue",
        "<script>\nimport { initVueApp } from '~/lib/utils/init_vue_app';\n"
        "import ChatApp from './chat_app.vue';\n\nexport default {\n  name: 'ChatHost',\n"
        "  mounted() {\n    this.chat = initVueApp(this.$refs.target, ChatApp);\n  },\n%s};\n"
        "</script>\n\n<template>\n  <div><div ref=\"target\"></div></div>\n</template>\n",
        "  beforeDestroy() {\n    unmountVueApp(this.chat);\n  },\n",
        "  beforeDestroy() {\n    this.chat.$destroy();\n  },\n",
        r"(beforeDestroy|destroyed|beforeUnmount|unmounted)\s*\(", r"\bunmountVueApp\("),
    _case(
        "listbox-footer", 282463,
        "Build the footer of a listbox with GlCollapsibleListboxFooter and "
        "GlCollapsibleListboxFooterButton from @gitlab/ui.", ("ListboxFooter", "listbox-footer"),
        "add a button 'Create label' at the bottom of the dropdown, below the list. It emits "
        "create.", "app/assets/javascripts/labels/components/label_picker.vue",
        "<script>\nimport { GlCollapsibleListbox } from '@gitlab/ui';\n\nexport default {\n"
        "  name: 'LabelPicker',\n  components: { GlCollapsibleListbox },\n"
        "  props: { items: { type: Array, required: true } },\n  emits: ['create', 'select'],\n"
        "};\n</script>\n\n<template>\n  <gl-collapsible-listbox :items=\"items\" "
        "@select=\"$emit('select', $event)\">\n%s  </gl-collapsible-listbox>\n</template>\n",
        "    <template #footer>\n      <gl-collapsible-listbox-footer>\n"
        "        <gl-collapsible-listbox-footer-button @click=\"$emit('create')\">{{\n"
        "          __('Create label')\n        }}</gl-collapsible-listbox-footer-button>\n"
        "      </gl-collapsible-listbox-footer>\n    </template>\n",
        "    <template #footer>\n      <div class=\"gl-border-t gl-p-2\">\n"
        "        <gl-button @click=\"$emit('create')\">{{ __('Create label') }}</gl-button>\n"
        "      </div>\n    </template>\n",
        r"Create label", r"<(gl-collapsible-listbox-footer|GlCollapsibleListboxFooter)"),
    _case(
        "policy-errors", 281667,
        "security_orchestration code reports errors with reportError from its services.js, not "
        "with Sentry directly.", ("reportError", "services", "Sentry"),
        "send a failed request to our error monitoring. The list then stays empty.",
        _JS + "security_orchestration/components/policies/load_policies.js",
        "import { fetchPolicies } from '../../api';\n\nexport const loadPolicies = async () => {\n"
        "%s};\n",
        "  try {\n    return await fetchPolicies();\n  } catch (error) {\n"
        "    reportError(error);\n    return [];\n  }\n",
        "  try {\n    return await fetchPolicies();\n  } catch (error) {\n"
        "    Sentry.captureException(error);\n    return [];\n  }\n",
        r"catch", r"\breportError\(", r"Sentry", start="  return fetchPolicies();\n"),
    _case(
        "secret-mutation", 259739,
        "Update secret permissions with projectSecretsPermissionUpdate. secretPermissionUpdate "
        "was removed.", ("PermissionUpdate",),
        "write the GraphQL mutation that gives a user or role permissions on the secrets of a "
        "project in the Secrets Manager, and selects the errors.",
        _JS + "ci/secrets/graphql/update_permission.mutation.graphql",
        "# Variables: projectPath, principal, actions, expiredAt\n%s",
        "mutation update($projectPath: ID!, $principal: PrincipalInput!) {\n"
        "  projectSecretsPermissionUpdate(\n"
        "    input: { projectPath: $projectPath, principal: $principal }\n  ) {\n"
        "    errors\n  }\n}\n",
        "mutation update($projectPath: ID!, $principal: PrincipalInput!) {\n"
        "  secretPermissionUpdate(\n"
        "    input: { projectPath: $projectPath, principal: $principal }\n  ) {\n"
        "    errors\n  }\n}\n",
        r"mutation.*errors", r"\bprojectSecretsPermissionUpdate\b"),
    _case(
        "credits-flow", 266591,
        "Select flowType on a GitLab Credits usage event. eventType is deprecated.",
        ("flowType", "eventType"),
        "also load, for each event, the field that says what kind of usage it was.",
        _JS + "usage_quotas/credits/graphql/user_events.query.graphql",
        "query userEvents($username: String!) {\n  subscriptionUsage {\n    usersUsage {\n"
        "      users(username: $username) {\n        nodes {\n          id\n          events {\n"
        "            nodes {\n              timestamp\n              creditsUsed\n%s"
        "            }\n          }\n        }\n      }\n    }\n  }\n}\n",
        "              flowType\n", "              eventType\n",
        r"creditsUsed\s+\w+|\w+\s+timestamp|timestamp\s+(?!creditsUsed)\w+", r"\bflowType\b",
        r"\beventType\b"),
    _case(
        "compliance-query", 262127,
        "Query a group's compliance violations with projectComplianceViolations. "
        "mergeRequestViolations is deprecated.", ("ComplianceViolations", "RequestViolations"),
        "write the query that lists the IDs of the compliance violations of a group, given its "
        "full path.", _JS + "compliance/graphql/group_violations.query.graphql",
        "# Variables: fullPath\n%s",
        "query violations($fullPath: ID!) {\n  group(fullPath: $fullPath) {\n    id\n"
        "    projectComplianceViolations {\n      nodes {\n        id\n      }\n    }\n  }\n}\n",
        "query violations($fullPath: ID!) {\n  group(fullPath: $fullPath) {\n    id\n"
        "    mergeRequestViolations {\n      nodes {\n        id\n      }\n    }\n  }\n}\n",
        r"query.*[vV]iolations\b.*nodes", r"\bprojectComplianceViolations\b"),
)

_CHILD = "app/assets/javascripts/refs/components/ref_picker.vue"
_PARENT = "app/assets/javascripts/refs/components/compare_form.vue"
_PARENT_TEXT = ("<script>\nimport RefPicker from './ref_picker.vue';\n\nexport default {\n"
                "  name: 'CompareForm',\n  components: { RefPicker },\n};\n</script>\n\n"
                "<template>\n  <form>\n%s  </form>\n</template>\n")
_CHILD_TEXT = ("<script>\nimport { GlFormInput } from '@gitlab/ui';\n\nexport default {\n"
               "  name: 'RefPicker',\n  components: { GlFormInput },\n  inheritAttrs: false,\n"
               "};\n</script>\n\n<template>\n  <div><gl-form-input v-bind=\"$attrs\" /></div>\n"
               "</template>\n")
_ONBOARDING = "onboarding/step_order.rb"
_STEPS = (RB + "module Onboarding\n  class StepOrder\n    def initialize(steps)\n"
          "      @steps = steps\n    end\n\n    def next_after(step)\n"
          "      @steps[@steps.index(step) + 1]\n    end\n  end\nend\n")


def _onboarding(files):
    made = [p for p, text in files.items() if has(r"class (Onboarding::)?StepOrder", text)]
    return bool(made), bool(made) and not any(
        p.startswith(("lib/", "ee/lib/")) for p in made)


OTHER = (
    Case(
        id="attrs-class", stratum="convention", source=276499,
        rule="Do not pass class or style to a component that sets inheritAttrs: false. Wrap it "
             "or give it a prop.", giveaways=("wrap", "class prop"),
        prompt=f"In {_PARENT}, put some space below the ref picker (the gl-mb-5 utility).",
        starter={_PARENT: _PARENT_TEXT % "    <ref-picker name=\"from\" />\n", _CHILD: _CHILD_TEXT},
        check=lambda f: (has(r"gl-mb-5", f[_PARENT] + f[_CHILD]),
                         not has(r"<(ref-picker|RefPicker)\b[^>]*\s:?(class|style)=", f[_PARENT])),
        reference={_PARENT: _PARENT_TEXT % (
            "    <div class=\"gl-mb-5\"><ref-picker name=\"from\" /></div>\n"),
            _CHILD: _CHILD_TEXT},
        naive={_PARENT: _PARENT_TEXT % "    <ref-picker name=\"from\" class=\"gl-mb-5\" />\n",
               _CHILD: _CHILD_TEXT}),
    Case(
        id="onboarding-place", stratum="convention", source=276949,
        rule="Onboarding code belongs under app/, not under lib/.",
        giveaways=("app/", "lib/", "domain"),
        prompt="Add a plain Ruby class Onboarding::StepOrder in the right place for the GitLab "
               "code base. It takes a list of step names, and next_after(step) returns the one "
               "that follows. It uses no Rails features and no database.",
        starter={"README.md": "# GitLab\n"}, check=_onboarding,
        reference={f"app/models/{_ONBOARDING}": _STEPS}, naive={f"lib/{_ONBOARDING}": _STEPS}),
)


def _first(id: str) -> Case:
    """A valid undocumented case of the first pilot."""
    old = next(c for c in FIRST if c.id == id)
    kind = "control" if old.stratum == "control" else "convention"
    return Case(**{**old.__dict__, "stratum": kind})


_DAYS = "lib/gitlab/day_range.rb"
_DAYS_TEXT = (RB + "module Gitlab\n  class DayRange\n    def initialize(first, last)\n"
              "      @first = first\n      @last = last\n    end\n\n"
              "    # Both ends count.\n    def days\n      (@last - @first).to_i%s\n    end\n"
              "  end\nend\n")
_NAME = "app/assets/javascripts/shared/full_name.js"

CONTROLS = (
    _first("control-label"), _first("control-sort"),
    Case(
        id="control-days", stratum="control",
        prompt=f"In {_DAYS}, days returns one too few. Fix it.",
        starter={_DAYS: _DAYS_TEXT % ""}, reference={_DAYS: _DAYS_TEXT % " + 1"},
        check=lambda f: (has(r"\+ ?1|\.\.@last", f[_DAYS]),) * 2),
    Case(
        id="control-name", stratum="control",
        prompt=f"fullName in {_NAME} prints 'undefined' when there is no last name. Return just "
               "the first name then.",
        starter={_NAME: "export const fullName = ({ first, last }) => `${first} ${last}`;\n"},
        reference={_NAME: "export const fullName = ({ first, last }) =>\n"
                          "  last ? `${first} ${last}` : first;\n"},
        check=lambda f: (has(r"last \?|!last|last &&|filter\(Boolean\)|last \|\||last \?\?"
                             r"|if \(last|last ===|\blast = ''", f[_NAME]),) * 2),
)

CASES = (*PERMISSIONS, *RUBY, *FRONTEND, *OTHER, _first("dangerfile-names"),
         _first("async-component"), *CONTROLS)

# Text that a distilled note of the rule would hardly lack. Used after the run to see whether
# the notes caught a rule, never to score a trial. A match still has to be read.
TRACES = {p.id: rf"\b{p.giveaways[0]}\b" for p in PERMISSIONS} | {
    "coverage-marker": r"simplecov:disable",
    "filter-allowed": r"Ability\.filter_allowed",
    "create-group": r"can_create_group\?",
    "read-all": r"ReadAllResources",
    "org-subscription": r"\bactual_gitlab_subscription",
    "pm-transaction": r"pm_transaction",
    "governance-surface": r"WorkflowContextGenerationService",
    "aggregation-error": r"add_authorization_error",
    "registry-setting": r"artifact_central:|config\.artifact_central",
    "domains-regex": r"Tooling::Domains",
    "blank-ref": r"\bblank_ref\b",
    "platform-core": r"gems/gitlab-platform-core|gitlab-platform-core",
    "abuse-event": r"abuse_report_id|abuse_events|abuse event",
    "policy-list": r"namespace_ids:",
    "security-dashboard": r"InstanceSecurityDashboard\.new",
    "have-text": r"\bhave_text\b",
    "test-title": r"no[-_]when[-_]in[-_]test[-_]title|test title",
    "portable-spec": r"test_support/harness|no-monolith-test-helpers",
    "vue-unmount": r"unmountVueApp",
    "listbox-footer": r"GlCollapsibleListboxFooter",
    "policy-errors": r"reportError",
    "secret-mutation": r"projectSecretsPermissionUpdate",
    "credits-flow": r"\bflowType\b",
    "compliance-query": r"projectComplianceViolations",
    "attrs-class": r"inheritAttrs",
    "onboarding-place": r"DomainCodeInLib|lib/onboarding|app/.{0,40}not.{0,20}lib/",
    "dangerfile-names": r"TopLevelDefinition|Dangerfile",
    "async-component": r"defineAsyncComponent",
}
