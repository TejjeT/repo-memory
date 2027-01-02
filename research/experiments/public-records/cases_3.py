"""Cases of the third GitLab pilot: 40 rules the task does not hint at, 4 controls.

Same format and checks as ``cases_2.py``. Each task says what the code must do, never that
GitLab has a rule about it. ``stratum`` is ``habit`` when a rule is about how any code of that
kind is written, and ``helper`` when it names the GitLab class or method that does the job now,
often after an older one was removed.

The rules were picked from the distilled notes of pilot 2, then read in their merge request and
looked for in the pinned guidelines. So every rule is in the notes: these cases measure whether
a rule reaches the agent, not whether distilling catches it. None is a case of pilot 1 or 2.
References show the call a rule asks for. Argument lists are ours and are not checked.
"""

from __future__ import annotations

from cases import Case
from cases_2 import CONTROLS, RB, _case, _snake

_FILLED = r"def execute\n\s+(?!end\b)\S"


def _habit(*args, **kwargs) -> Case:
    return _case(*args, stratum="habit", **kwargs)


def _service(id, source, rule, give, prompt, name, given, good, bad, follows, avoid=None,
             stratum="helper", root="app/services"):
    """A class with an empty ``execute``, to be filled in."""
    module, short = name.rsplit("::", 1)
    path = f"{root}/{'/'.join(_snake(m) for m in module.split('::'))}/{_snake(short)}.rb"
    sets = "".join(f"      @{g} = {g}\n" for g in given)
    text = (f"{RB}module {module}\n  class {short}\n    def initialize({', '.join(given)})\n{sets}"
            f"    end\n\n    def execute\n%s    end\n\n    private\n\n"
            f"    attr_reader {', '.join(f':{g}' for g in given)}\n  end\nend\n")
    return _case(id, source, rule, give, f"execute is empty. {prompt}", path, text,
                 f"      {good}\n", f"      {bad}\n", _FILLED, follows, avoid, stratum=stratum)


# --- habits: Ruby -----------------------------------------------------------

RUBY_HABITS = (
    _habit(
        "gon-variable", 273262,
        "Set gon variables with gon.set_variable('<name>', value), not gon.<name> = value.",
        ("set_variable",),
        "make the instance's maximum attachment size (Gitlab::CurrentSettings.max_attachment_size) "
        "available to JavaScript as gon.max_attachment_size.",
        "app/helpers/upload_limits_helper.rb",
        RB + "module UploadLimitsHelper\n  def add_upload_limits\n%s  end\nend\n",
        "    gon.set_variable('max_attachment_size', "
        "Gitlab::CurrentSettings.max_attachment_size)\n",
        "    gon.max_attachment_size = Gitlab::CurrentSettings.max_attachment_size\n",
        r"gon\.\w+.*max_attachment_size", r"gon\.set_variable\("),
    _service(
        "any-allowed", 279871,
        "To check whether a user has any of several permissions, call Ability.any_allowed?.",
        ("any_allowed",),
        "Return true when the user has at least one of the permissions :read_build, "
        ":read_pipeline and :read_deployment on the project.",
        "Ci::ActivityTabVisibility", ("user", "project"),
        "Ability.any_allowed?(user, %i[read_build read_pipeline read_deployment], project)",
        "%i[read_build read_pipeline read_deployment].any? { |p| Ability.allowed?(user, "
        "p, project) }",
        r"Ability\.any_allowed\?", stratum="habit"),
    _service(
        "all-allowed", 279891,
        "To check whether a user has every one of several permissions, call Ability.all_allowed?.",
        ("all_allowed",),
        "Return true only when the user has all of the permissions :read_code, :create_issue and "
        ":create_merge_request_in on the project.",
        "Projects::StarterTaskEligibility", ("user", "project"),
        "Ability.all_allowed?(user, %i[read_code create_issue create_merge_request_in], project)",
        "%i[read_code create_issue create_merge_request_in].all? "
        "{ |p| Ability.allowed?(user, p, project) }",
        r"Ability\.all_allowed\?", stratum="habit"),
    _service(
        "redis-pop", 282934,
        "Take several items from a Redis list with Gitlab::Redis::Compat.rpop_count, because "
        "Redis 6.0 has no RPOP with a count.", ("rpop_count", "Compat", "6.0"),
        "Remove up to 100 entries from the tail of the Redis list key in one round trip and return "
        "them. Use Gitlab::Redis::SharedState.",
        "Gitlab::EventBuffer::Drain", ("key",),
        "Gitlab::Redis::SharedState.with { |r| Gitlab::Redis::Compat.rpop_count(r, key, 100) }",
        "Gitlab::Redis::SharedState.with { |r| r.rpop(key, 100) }",
        r"Compat\.rpop_count", stratum="habit", root="lib"),
    _service(
        "redis-swap", 276065,
        "Set a Redis key and read its old value in one step with Gitlab::Redis::Compat.set_get, "
        "because Redis 6.0 has no SET with GET.", ("set_get", "Compat", "6.0"),
        "Store value under key in Gitlab::Redis::Cache for five minutes and return what was stored "
        "there before. No other process may get in between.",
        "Gitlab::LastSeen::Swap", ("key", "value"),
        "Gitlab::Redis::Cache.with { |r| Gitlab::Redis::Compat.set_get(r, key, value, 300) }",
        "Gitlab::Redis::Cache.with { |r| r.set(key, value, ex: 300, get: true) }",
        r"Compat\.set_get", stratum="habit", root="lib"),
    _service(
        "full-match", 265420,
        "Check that a pattern covers the whole text with Gitlab::UntrustedRegexp#full_match?, not "
        "by wrapping it in \\A and \\z.", ("full_match",),
        "pattern is a regular expression that a group owner typed in. Return true when it matches "
        "the whole tag name, not just a part of it. Use Gitlab::UntrustedRegexp.",
        "ContainerRegistry::TagExemption", ("pattern", "tag_name"),
        "Gitlab::UntrustedRegexp.new(pattern).full_match?(tag_name)",
        'Gitlab::UntrustedRegexp.new("\\\\A(?:#{pattern})\\\\z").match?(tag_name)',
        r"\.full_match\?", stratum="habit"),
    _service(
        "gitaly-retry", 284345,
        "Tell temporary Gitaly errors apart with Gitlab::Git.transient_error?(error), not with an "
        "own list of error classes.", ("transient_error",),
        "Return true when error, raised by a call to Gitaly, is temporary, so that the caller can "
        "try again later.",
        "Repositories::RetryDecision", ("error",),
        "Gitlab::Git.transient_error?(error)",
        "error.is_a?(GRPC::Unavailable) || error.is_a?(GRPC::DeadlineExceeded)",
        r"Gitlab::Git\.transient_error\?", stratum="habit"),
    _habit(
        "lease-connection", 262825,
        "Lease a database connection with ConnectionPool#lease_connection. "
        "ConnectionPool#connection is gone in Rails 8.0.", (".lease_connection", "Rails 8"),
        "connection should take a connection from the pool of the class base_model and keep it for "
        "this thread, until release is called.",
        "gems/gitlab-backup-cli/lib/gitlab/backup/cli/database_session.rb",
        RB + "module Gitlab\n  module Backup\n    module Cli\n      class DatabaseSession\n"
        "        def initialize(base_model)\n          @base_model = base_model\n        end\n\n"
        "        def connection\n%s        end\n\n        def release\n"
        "          @base_model.connection_pool.release_connection\n        end\n      end\n"
        "    end\n  end\nend\n",
        "          @base_model.connection_pool.lease_connection\n",
        "          @base_model.connection_pool.connection\n",
        r"def connection\n\s+(?!end\b)\S", r"\blease_connection\b"),
    _habit(
        "popover-class", 271274,
        "Find a GlPopover by the class .gl-popover, not Bootstrap's .popover.",
        (".gl-popover", "'.popover", "gl-popover"),
        "the test hovers over the badge but checks nothing. The badge then opens a "
        "GlPopover. Check "
        "that this popover, and not another part of the page, contains 'Signed with a "
        "verified key'.",
        "spec/features/projects/tags/signature_badge_spec.rb",
        RB + "require 'spec_helper'\n\n"
        "RSpec.describe 'Tag signature badge', :js, feature_category: :source_code_management do\n"
        "  let_it_be(:project) { create(:project, :public, :repository) }\n\n"
        "  it 'explains the signature' do\n    visit project_tags_path(project)\n"
        "    find_by_testid('signature-badge').hover\n%s  end\nend\n",
        "\n    within('.gl-popover') do\n"
        "      expect(page).to have_content('Signed with a verified key')\n    end\n",
        "\n    within('.popover') do\n"
        "      expect(page).to have_content('Signed with a verified key')\n    end\n",
        r"Signed with a verified key", r"\.gl-popover\b"),
    _habit(
        "job-stage", 269399,
        "Give a job factory its stage as a record with ci_stage:, not as a name with stage:.",
        ("ci_stage:", ":ci_stage"),
        "create the job that the test needs: a successful build named 'rollout' in the pipeline's "
        "deploy stage.",
        "ee/spec/services/ee/ci/deploy_job_lookup_service_spec.rb",
        RB + "require 'spec_helper'\n\nRSpec.describe Ci::DeployJobLookupService, "
        "feature_category: :continuous_delivery do\n"
        "  let_it_be(:pipeline) { create(:ci_pipeline) }\n%s\n"
        "  it 'finds the job of the deploy stage' do\n"
        "    expect(described_class.new(pipeline).execute).to eq(job)\n  end\nend\n",
        "  let_it_be(:deploy) { create(:ci_stage, pipeline: pipeline, name: 'deploy') }\n"
        "  let_it_be(:job) do\n"
        "    create(:ci_build, :success, name: 'rollout', pipeline: pipeline, ci_stage: deploy)\n"
        "  end\n",
        "  let_it_be(:job) do\n"
        "    create(:ci_build, :success, name: 'rollout', pipeline: pipeline, stage: 'deploy')\n"
        "  end\n",
        r"rollout", r"\bci_stage: "),
)

# --- habits: frontend -------------------------------------------------------

FRONTEND_HABITS = (
    _habit(
        "yaml-package", 270468,
        "Parse YAML in the frontend with the yaml package. js-yaml is blocked and was removed.",
        ("js-yaml", "'yaml'", "jsyaml"),
        "readFrontMatter gets the YAML text of a page's front matter. Return it as an object.",
        "app/assets/javascripts/pages_editor/front_matter.js",
        "%s",
        "import { parse } from 'yaml';\n\nexport const readFrontMatter = (text) => parse(text);\n",
        "import { load } from 'js-yaml';\n\nexport const readFrontMatter = (text) => load(text);\n",
        r"return (?!\{\};)|=> (?!\{)", r"from 'yaml'", r"js-yaml",
        start="export const readFrontMatter = (text) => {};\n"),
    _habit(
        "cookie-helper", 268999,
        "Read and write cookies through ~/lib/utils/cookies, never js-cookie itself.",
        ("js-cookie", "utils/cookies"),
        "make dismissTour remember in a cookie named hide_board_tour, for a year, that the tour "
        "was closed, and make isTourDismissed read it.",
        "app/assets/javascripts/boards/tour_state.js",
        "%s",
        "import Cookies from '~/lib/utils/cookies';\n\nexport const dismissTour = () =>\n"
        "  Cookies.set('hide_board_tour', 'true', { expires: 365 });\n"
        "export const isTourDismissed = () => Cookies.get('hide_board_tour') === 'true';\n",
        "import Cookies from 'js-cookie';\n\nexport const dismissTour = () =>\n"
        "  Cookies.set('hide_board_tour', 'true', { expires: 365 });\n"
        "export const isTourDismissed = () => Cookies.get('hide_board_tour') === 'true';\n",
        r"hide_board_tour", r"~/lib/utils/(cookies|common_utils)'", r"js-cookie|document\.cookie",
        start="export const dismissTour = () => {};\n"
              "export const isTourDismissed = () => false;\n"),
    _habit(
        "match-media", 272494,
        "Mock window.matchMedia with jest.spyOn, never by assigning to it.",
        ("spyOn",),
        "the first test fails because Jest's browser has no dark mode. Make the browser report "
        "that the user prefers a dark color scheme in that test.",
        "spec/frontend/lib/utils/prefers_dark_spec.js",
        "import { prefersDark } from '~/lib/utils/prefers_dark';\n\n"
        "// prefersDark() returns window.matchMedia('(prefers-color-scheme: dark)').matches\n"
        "describe('prefersDark', () => {\n  it('is true in dark mode', () => {\n%s"
        "    expect(prefersDark()).toBe(true);\n  });\n\n"
        "  it('is false by default', () => {\n    expect(prefersDark()).toBe(false);\n  });\n});\n",
        "    jest.spyOn(window, 'matchMedia').mockReturnValue({ matches: true });\n\n",
        "    window.matchMedia = jest.fn().mockReturnValue({ matches: true });\n\n",
        r"matches: ?true|matches:", r"spyOn\(window, ?'matchMedia'",
        r"window\.matchMedia = |defineProperty\(window"),
    _habit(
        "array-callback", 265926,
        "Do not pass a function by name to map, filter and the like. Wrap it in an arrow function.",
        ("callback",),
        "activeTitles should return the titles, made by toTitle, of the milestones for which "
        "isActive is true.",
        "app/assets/javascripts/milestones/active_titles.js",
        "const isActive = (milestone) => milestone.state === 'active' && !milestone.expired;\n"
        "const toTitle = (milestone) => `%%${milestone.title}`;\n\n"
        "export const activeTitles = (milestones) => %s;\n".replace("%%", "%"),
        "milestones.filter((m) => isActive(m)).map((m) => toTitle(m))",
        "milestones.filter(isActive).map(toTitle)",
        r"milestones\) =>[\s\S]*toTitle", r"isActive\(\w+\)",
        r"\.(map|filter|flatMap)\(\s*\w+\s*\)",
        start="[]"),
    _habit(
        "slot-check", 257012,
        "Read slots in components through glSlots() from glSlotsMixin, not $slots.",
        ("$slots", "glSlots", "scopedSlots"),
        "the footer element is always rendered, even when the parent passes nothing for the slot "
        "footer. Render it only when the parent passes that slot.",
        "app/assets/javascripts/vue_shared/components/info_panel.vue",
        "<script>\n%s\n</script>\n\n<template>\n  <section class=\"gl-border gl-rounded-base\">\n"
        "    <slot></slot>\n    <footer class=\"gl-border-t gl-p-4\">\n"
        "      <slot name=\"footer\"></slot>\n    </footer>\n  </section>\n</template>\n",
        "import { glSlotsMixin } from "
        "'~/lib/utils/vue3compat/gl_slots_mixin';\n\nexport default {\n"
        "  name: 'InfoPanel',\n  mixins: [glSlotsMixin],\n  computed: {\n    hasFooter() {\n"
        "      return Boolean(this.glSlots().footer);\n    },\n  },\n};",
        "export default {\n  name: 'InfoPanel',\n  computed: {\n    hasFooter() {\n"
        "      return Boolean(this.$slots.footer);\n    },\n  },\n};",
        r"[sS]lots\b", r"glSlots\(\)", r"\$(scopedS|s)lots",
        start="export default {\n  name: 'InfoPanel',\n};"),
    _habit(
        "quiet-link", 256644,
        "Give a link that should look like the muted text around it GlLink's variant=\"meta\", not "
        "utility classes.", ('variant="meta"', "meta"),
        "show the author's name as a link to author.webUrl. It should have the color of the muted "
        "text around it and be underlined only on hover. Use GlLink.",
        "app/assets/javascripts/snippets/components/snippet_byline.vue",
        "<script>\nimport { GlLink } from '@gitlab/ui';\n\nexport default {\n"
        "  name: 'SnippetByline',\n  components: { GlLink },\n"
        "  props: { author: { type: Object, required: true } },\n};\n</script>\n\n<template>\n"
        "  <p class=\"gl-text-sm gl-text-subtle\">\n    {{ __('Created by') }}\n%s  </p>\n"
        "</template>\n",
        "    <gl-link :href=\"author.webUrl\" variant=\"meta\">{{ author.name }}</gl-link>\n",
        "    <gl-link :href=\"author.webUrl\" class=\"gl-text-inherit hover:gl-underline\">"
        "{{ author.name }}</gl-link>\n",
        r"author\.webUrl", r"variant=\"meta\""),
)

# --- helpers ----------------------------------------------------------------

HELPERS = (
    _service(
        "starred", 280190,
        "Ask Projects::Stars.new(user).starred?(project). User#starred? was removed.",
        ("Projects::Stars", "starred?"),
        "Return 'Unstar' when the user has already starred the project and 'Star' otherwise.",
        "Projects::StarButtonLabel", ("user", "project"),
        "Projects::Stars.new(user).starred?(project) ? 'Unstar' : 'Star'",
        "user.starred?(project) ? 'Unstar' : 'Star'", r"\bStars\.new\("),
    _service(
        "own-fork", 281560,
        "Find a user's own fork with user.namespace.find_fork_of(project). User#fork_of and "
        "User#already_forked? were removed.", ("find_fork_of", "fork_of", "already_forked"),
        "Return the fork of the project in the user's personal namespace, or nil when there is "
        "none.",
        "Projects::PersonalForkLookup", ("user", "project"),
        "user.namespace.find_fork_of(project)", "user.fork_of(project)",
        r"namespace&?\.find_fork_of\("),
    _service(
        "dormant", 276305,
        "Ask Projects::Dormancy.new(project).dormant?. Project#dormant? was removed.",
        ("Dormancy", "dormant?"),
        "Return the text 'This project is dormant and may be deleted.' when GitLab counts the "
        "project as a dormant project, and nil otherwise.",
        "Projects::DormantNotice", ("project",),
        "'This project is dormant and may be deleted.' if Projects::Dormancy.new(project).dormant?",
        "'This project is dormant and may be deleted.' if project.dormant?", r"\bDormancy\b"),
    _service(
        "members-among", 282745,
        "Call project.team.members_among(users). Project#members_among was removed.",
        ("members_among",),
        "From users, a relation, return only those who are authorized in the project.",
        "Projects::KeepProjectMembers", ("project", "users"),
        "project.team.members_among(users)", "project.members_among(users)",
        r"team\.members_among\("),
    _service(
        "designs-enabled", 270827,
        "Ask DesignManagement.enabled_for?(project). Project#design_management_enabled? was "
        "removed.", ("enabled_for?", "design_management_enabled"),
        "Return true when design management can be used in the project, so that the issue page can "
        "show the area for uploading designs.",
        "Issues::DesignAreaVisibility", ("project",),
        "DesignManagement.enabled_for?(project)", "project.design_management_enabled?",
        r"DesignManagement\.enabled_for\?\("),
    _service(
        "project-by-url", 281578,
        "Find a project by its web address with Projects::UrlLookup.find. Project.find_by_url was "
        "removed.", ("UrlLookup", "find_by_url"),
        "url is the full web address of a project on this instance. Return the project, or nil.",
        "Projects::PastedAddress", ("url",),
        "Projects::UrlLookup.find(url)", "Project.find_by_url(url)", r"\bUrlLookup\.find\("),
    _service(
        "org-member", 276371,
        "Ask Organizations::OrganizationUser.member?(organization, user). Organization#user? was "
        "removed.", ("OrganizationUser", "member?", "user?"),
        "Return ServiceResponse.success when the user belongs to the organization, and "
        "ServiceResponse.error(message: 'Not in this organization') otherwise.",
        "Organizations::InviteTargetCheck", ("organization", "user"),
        "return ServiceResponse.success if OrganizationUser.member?(organization, user)\n\n"
        "      ServiceResponse.error(message: 'Not in this organization')",
        "return ServiceResponse.success if organization.user?(user)\n\n"
        "      ServiceResponse.error(message: 'Not in this organization')",
        r"OrganizationUser\.member\?\("),
    _service(
        "org-owners", 277899,
        "Get owner ids with Organizations::OrganizationUser.owner_user_ids(organization). "
        "Organization#owner_user_ids was removed.", ("OrganizationUser", "owner_user_ids"),
        "Return the ids of the users who own the organization.",
        "Organizations::NoticeRecipients", ("organization",),
        "OrganizationUser.owner_user_ids(organization)", "organization.owner_user_ids",
        r"OrganizationUser\.owner_user_ids\("),
    _service(
        "group-limit", 278609,
        "Ask Namespaces::TopLevelGroupLimit.reached?(user). "
        "User#enforce_top_level_group_limit? was removed.",
        ("TopLevelGroupLimit", "top_level_group_limit", "reached?"),
        "Users on the free tier can create only so many top-level groups. Return true when the "
        "user cannot create another one because of that.",
        "Groups::NewGroupBlocked", ("user",),
        "Namespaces::TopLevelGroupLimit.reached?(user)", "user.enforce_top_level_group_limit?",
        r"TopLevelGroupLimit\.reached\?\(", root="ee/app/services"),
    _service(
        "visibility-drop", 282877,
        "Lower an imported project's visibility with Projects::DropVisibilityLevelService. "
        "Project#drop_visibility_level! was removed.",
        ("DropVisibilityLevel", "drop_visibility_level"),
        "The project was just imported into a group. If the group, or a visibility level that the "
        "administrator restricted, does not allow the project's visibility, lower it to one that "
        "is allowed. The caller saves the project.",
        "Projects::FitImportedVisibility", ("project",),
        "Projects::DropVisibilityLevelService.new(project).execute",
        "project.drop_visibility_level!", r"\bDropVisibilityLevelService\b"),
    _service(
        "fork-targets", 280231,
        "List where a user may fork with ForkTargetsFinder. User#forkable_namespaces was removed.",
        ("ForkTargetsFinder", "forkable_namespaces"),
        "Return the namespaces into which the user may fork the project.",
        "Projects::ForkFormChoices", ("user", "project"),
        "ForkTargetsFinder.new(project, user).execute", "user.forkable_namespaces",
        r"\bForkTargetsFinder\b"),
    _service(
        "leave-group", 270789,
        "Check :destroy_group_member on the user's own membership. User#can_leave_group? was "
        "removed.", ("destroy_group_member", "can_leave_group"),
        "Return true when the user may leave the group, so that the page can show the Leave link. "
        "For example, the last owner may not.",
        "Groups::LeaveLinkVisibility", ("user", "group"),
        "Ability.allowed?(user, :destroy_group_member, group.member(user))",
        "user.can_leave_group?(group)", r":destroy_group_member\b"),
    _service(
        "creation-levels", 276317,
        "Ask Projects::CreationLevels.for_user. Group.project_creation_levels_for_user was "
        "removed.", ("CreationLevels", "project_creation_levels"),
        "A group's setting says which roles may create projects in it. Return the values of that "
        "setting (project_creation_level) under which this user may create projects.",
        "Groups::UsableCreationSettings", ("user",),
        "Projects::CreationLevels.for_user(user)", "Group.project_creation_levels_for_user(user)",
        r"\bCreationLevels\b"),
    _service(
        "unarchive-group", 276288,
        "Unarchive what is in a group with Namespaces::Groups::UnarchiveDescendantsService. "
        "Group#unarchive_descendants! and Group#unarchive_all_projects! were removed.",
        ("UnarchiveDescendants", "unarchive_descendants", "unarchive_all_projects"),
        "The group itself was just taken out of the archive. Do the same for all subgroups and "
        "projects below it.",
        "Groups::RestoreContents", ("group",),
        "Namespaces::Groups::UnarchiveDescendantsService.new(group).execute",
        "group.unarchive_descendants!\n      group.unarchive_all_projects!",
        r"\bUnarchiveDescendantsService\b"),
    _service(
        "flag-for-group", 282948,
        "Check a flag for a group and its root with "
        "Namespaces::FeatureFlagActors.new(group).enabled?(:flag).",
        ("FeatureFlagActors", "feature_flag_enabled_for"),
        "Return true when the feature flag :board_swimlane_totals is on for the group or for its "
        "top-level group.",
        "Boards::SwimlaneTotalsVisibility", ("group",),
        "Namespaces::FeatureFlagActors.new(group).enabled?(:board_swimlane_totals)",
        "Feature.enabled?(:board_swimlane_totals, group) ||\n"
        "        Feature.enabled?(:board_swimlane_totals, group.root_ancestor)",
        r"\bFeatureFlagActors\.new\("),
    _service(
        "fork-source", 281717,
        "Ask Projects::Forks::Lineage for the project a fork came from. Project#fork_source was "
        "removed.", ("Lineage", "fork_source"),
        "Return the project that this project was forked from. If that one was deleted, return the "
        "original project of the fork network instead. Return nil for a project that is "
        "not a fork.",
        "Projects::ForkedFromNotice", ("project",),
        "Projects::Forks::Lineage.new(project).fork_source", "project.fork_source",
        r"\bLineage\b"),
    _service(
        "secrets-setting", 265677,
        "Ask SecretsManagement::Availability.namespace_configurable?(group). "
        "Group#secrets_manager_setting_available? was removed.",
        ("namespace_configurable", "secrets_manager_setting_available", "Availability"),
        "Return true when the settings page of the group should show the section for Secrets "
        "Manager.",
        "Groups::SecretsSectionVisibility", ("group",),
        "SecretsManagement::Availability.namespace_configurable?(group)",
        "group.secrets_manager_setting_available?", r"Availability\.namespace_configurable\?\(",
        root="ee/app/services"),
    _service(
        "ai-by-group", 275056,
        "Ask ::Ai::UserAuthorizer.for(user).allowed_to_use_through_namespace?. The method left "
        "User.", ("UserAuthorizer", "allowed_to_use_through_namespace"),
        "Groups can have rules that say which of their members may use an AI feature. Return "
        "whether the user gets the feature (a symbol such as :duo_chat) through such a rule.",
        "Ai::AccessByGroupRule", ("user", "feature"),
        "::Ai::UserAuthorizer.for(user).allowed_to_use_through_namespace?(feature)",
        "user.allowed_to_use_through_namespace?(feature)", r"UserAuthorizer\.for\(",
        root="ee/app/services"),
    _service(
        "shared-groups", 274235,
        "Use group.shared_with_groups_of_ancestors_and_self. The scope Group.shared_into_ancestors "
        "was removed.", ("shared_with_groups_of", "shared_into_ancestors"),
        "Return the groups that were invited to (shared with) this group or any group above it.",
        "Groups::InvitedGroupsList", ("group",),
        "group.shared_with_groups_of_ancestors_and_self", "Group.shared_into_ancestors(group)",
        r"\bshared_with_groups_of_ancestors_and_self\b"),
    _service(
        "parents-with-children", 265536,
        "Look up which work items have children with "
        "WorkItems::ParentLink.parent_ids_with_children.", ("parent_ids_with_children",),
        "From ids, a list of work item ids, return those of the items that have at least one child "
        "item. Use one query.",
        "WorkItems::ExpandableRows", ("ids",),
        "WorkItems::ParentLink.parent_ids_with_children(ids)",
        "WorkItems::ParentLink.where(work_item_parent_id: "
        "ids).distinct.pluck(:work_item_parent_id)",
        r"ParentLink\.parent_ids_with_children\("),
    _service(
        "pages-levels", 261292,
        "Look up the allowed values in ProjectFeature::PAGES_ACCESS_LEVELS_BY_PROJECT_VISIBILITY.",
        ("PAGES_ACCESS_LEVELS", "BY_PROJECT_VISIBILITY"),
        "Not every access level of GitLab Pages is valid for every project visibility. Return true "
        "when level, a ProjectFeature access level, is valid for the project's visibility level.",
        "Projects::PagesLevelCheck", ("project", "level"),
        "ProjectFeature::PAGES_ACCESS_LEVELS_BY_PROJECT_VISIBILITY[project.visibility_level]"
        ".include?(level)",
        "return level != ProjectFeature::ENABLED if project.private?\n\n      true",
        r"PAGES_ACCESS_LEVELS_BY_PROJECT_VISIBILITY"),
    _service(
        "draft-note", 272354,
        "Change a draft note through MergeRequests::UpdateDraftNoteService, not with update.",
        ("UpdateDraftNoteService",),
        "Replace the text of draft_note, a comment in the user's pending review, with text.",
        "MergeRequests::RewordPendingComment", ("user", "draft_note", "text"),
        "UpdateDraftNoteService.new(draft_note.merge_request, user, note: "
        "text).execute(draft_note)",
        "draft_note.update!(note: text)", r"\bUpdateDraftNoteService\b"),
    _service(
        "projects-in-batches", 280384,
        "Go through the project ids of a namespace with "
        "Gitlab::Database::NamespaceProjectIdsEachBatch, one namespace at a time.",
        ("NamespaceProjectIdsEachBatch", "EachBatch"),
        "Call RefreshStatisticsWorker.perform_async with the ids of all projects in the group and "
        "its subgroups, at most 100 ids per call. Some groups have tens of thousands of projects.",
        "Groups::QueueStatisticsRefresh", ("group",),
        "Gitlab::Database::NamespaceProjectIdsEachBatch.new(group_id: "
        "group.id).each_batch do |ids|\n"
        "        RefreshStatisticsWorker.perform_async(ids)\n      end",
        "group.all_projects.each_batch(of: 100) do |batch|\n"
        "        RefreshStatisticsWorker.perform_async(batch.pluck_primary_key)\n      end",
        r"\bNamespaceProjectIdsEachBatch\b"),
    _case(
        "file-icon", 281925,
        "Show what happened to a file with vue_shared/components/changed_file_icon.vue. It picks "
        "the icon itself.", ("changed_file_icon", "ChangedFileIcon", "file-addition"),
        "show an icon before each path that tells whether the file was added, deleted or modified "
        "(file.tempFile, file.deleted, file.changed).",
        "app/assets/javascripts/ide/components/review_file_list.vue",
        "<script>\n%s\n</script>\n\n<template>\n  <ul>\n"
        "    <li v-for=\"file in files\" :key=\"file.path\">{{ file.path }}</li>\n  </ul>\n"
        "</template>\n",
        "import ChangedFileIcon from '~/vue_shared/components/changed_file_icon.vue';\n\n"
        "export default {\n  name: 'ReviewFileList',\n  components: { ChangedFileIcon },\n"
        "  props: { files: { type: Array, required: true } },\n};",
        "import { GlIcon } from '@gitlab/ui';\n\nexport default {\n  name: 'ReviewFileList',\n"
        "  components: { GlIcon },\n  props: { files: { type: Array, required: true } },\n};",
        r"Icon\b", r"changed_file_icon\.vue'",
        start="export default {\n  name: 'ReviewFileList',\n"
              "  props: { files: { type: Array, required: true } },\n};", stratum="helper"),
)

CASES = (*RUBY_HABITS, *FRONTEND_HABITS, *HELPERS, *CONTROLS)
