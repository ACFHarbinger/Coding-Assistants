#include "screens/studio/studio_model.hpp"

#include <cassert>
#include <iostream>
#include <string>

using namespace rp::dashboard::studio;
using rp::dashboard::json_util::json_parse;
using rp::dashboard::json_util::json_stringify;

int main() {
    // Validation rules matching control/src/dashboard/review/studio.py
    assert(is_valid_asset_id("charlotte_portrait_v1"));
    assert(!is_valid_asset_id(""));
    assert(!is_valid_asset_id("../bad"));
    assert(!is_valid_asset_id("-leading-dash"));
    assert(!validate_prompt_text("   ").empty());
    assert(!validate_prompt_text(std::string(4001, 'a')).empty());
    assert(validate_prompt_text("card art, clean ink lines").empty());

    BoardDraft draft{"hero_card_01", "character_sheet", "Stage 1 portrait", "cel-shaded portrait", 42};
    assert(validate_board_draft(draft).empty());

    BoardDraft bad_seed = draft;
    bad_seed.seed = -1;
    assert(!validate_board_draft(bad_seed).empty());
    bad_seed.seed = kMaxSeed + 1;
    assert(!validate_board_draft(bad_seed).empty());

    // Payloads & routes
    const JsonValue create_body = build_create_board_payload(draft);
    assert(create_body.find("asset_id")->as_string() == "hero_card_01");
    assert(create_body.find("seed")->as_int() == 42);
    assert(add_variant_path("abc123") == "/studio/boards/abc123/variant");
    assert(assist_board_path("abc123") == "/studio/boards/abc123/assist");
    assert(accept_variant_path("abc123") == "/studio/boards/abc123/accept");

    const JsonValue accept_body = build_accept_payload("v2", true);
    assert(accept_body.find("variant_id")->as_string() == "v2");
    assert(accept_body.find("queue")->as_bool() == true);

    // Workflows & boards parsing + filter
    JsonValue wf_json;
    assert(json_parse(R"({"workflows":["character_sheet","bg_pass"]})", wf_json));
    const auto wfs = parse_workflows_response(wf_json);
    assert(wfs.size() == 2);
    const auto choices = effective_workflow_choices(wfs, "custom_wf");
    assert(choices.size() == 3 && choices[0] == "custom_wf");

    JsonValue boards_json;
    assert(json_parse(R"({
      "boards": [
        {
          "id": "aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa",
          "asset_id": "charlotte_01",
          "workflow": "character_sheet",
          "brief": "Fencing hall portrait",
          "prompt": "clean anime portrait",
          "seed": 123,
          "status": "draft",
          "variants": [
            {"id": "v1", "source": "human", "prompt": "clean anime portrait", "accepted": true},
            {"id": "v2", "source": "llm", "prompt": "clean anime portrait, dramatic light", "accepted": false}
          ]
        },
        {
          "id": "bbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbb",
          "asset_id": "scarlett_01",
          "workflow": "bg_pass",
          "brief": "Library lounge",
          "prompt": "warm evening library",
          "seed": 456,
          "status": "review",
          "variants": []
        }
      ]
    })", boards_json));

    const auto boards = parse_boards_response(boards_json);
    assert(boards.size() == 2);
    assert(boards[0].variants.size() == 2 && boards[0].variants[1].source == "llm");
    assert(filter_boards(boards, "fencing").size() == 1);
    assert(filter_boards(boards, "REVIEW").size() == 1);
    assert(filter_boards(boards, "").size() == 2);
    assert(find_board(boards, "aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa").has_value());

    // Round-trip serialization
    const auto rt = StudioBoard::from_json(boards[0].to_json());
    assert(rt.id == boards[0].id && rt.variants.size() == 2);

    std::cout << "studio_core_tests: ALL PASSED\n";
    return 0;
}
