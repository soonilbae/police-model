"""sft §42.2 합성 입력 생성기와 기대 토큰 계산."""

from pmodel_sft import chat

# tokenizers·transformers 는 함수 안에서만(학습 env 하위 프로세스 전용 — .venv 수집에서 가져오기 오류가 나지 않게)

HEAD = "<|channel>thought\n<channel|>"
MARKED = (
    "{{ bos_token }}{% for m in messages %}{{ '<|turn>' + m.role + '\\n' }}"
    "{% if m.role == 'assistant' %}{% generation %}{{ m.content + '<turn|>' }}"
    "{% endgeneration %}{% else %}{{ m.content + '<turn|>' }}{% endif %}"
    "{{ '\\n' }}{% endfor %}{% if add_generation_prompt %}"
    "{{ '<|turn>assistant\\n<|channel>thought\\n<channel|>' }}{% endif %}"
)


def render_cases(directory):
    from tokenizers import Tokenizer, models, pre_tokenizers  # noqa: PLC0415
    from transformers import PreTrainedTokenizerFast  # noqa: PLC0415

    symbols = ["[UNK]", "<pad>", "<bos>", "<|turn>", "<|channel>", "<channel|>"]
    vocab = {token: i for i, token in enumerate(symbols + list("abcdefghijklmnopqrstuvwxyzAB12\n"))}
    vocab["<turn|>"] = 106
    for i in range(max(vocab.values())):
        if i not in vocab.values():
            vocab[f"unused{i}"] = i
    raw = Tokenizer(models.WordLevel(vocab, unk_token="[UNK]"))
    raw.pre_tokenizer = pre_tokenizers.Split("", behavior="isolated")
    tok = PreTrainedTokenizerFast(
        tokenizer_object=raw,
        bos_token="<bos>",
        unk_token="[UNK]",
        additional_special_tokens=[*symbols[3:], "<turn|>"],
    )
    tok.chat_template = MARKED.replace("{% generation %}", "").replace("{% endgeneration %}", "")
    tok.save_pretrained(directory)
    results = {}
    turns = [("user", "a"), ("assistant", "A1"), ("user", "b"), ("assistant", "A2")]
    for name, pairs in (
        ("single", turns[:2]),
        ("system", [("system", "s"), *turns[:2]]),
        ("multi", turns),
    ):
        messages = [{"role": role, "content": content} for role, content in pairs]
        record = {"id": name, "messages": messages}
        entry = {"turn_end": "<turn|>", "gen_head_extra": HEAD}
        renderer = chat.Renderer(directory, None, entry, marked_text=MARKED)
        analysis = renderer.analyze(record)
        expected_ids = []
        expected_mask = []
        for index, (role, content) in enumerate(pairs):
            prefix = ("<bos>" if index == 0 else "") + f"<|turn>{role}\n"
            if index == len(pairs) - 1:
                prefix += HEAD
            for text, learn in (
                (prefix, False),
                (content + "<turn|>", role == "assistant"),
                ("\n", False),
            ):
                ids = tok.encode(text, add_special_tokens=False)
                expected_ids.extend(ids)
                expected_mask.extend([int(learn)] * len(ids))
        results[name] = [
            analysis.problem,
            analysis.ids == expected_ids,
            analysis.mask == expected_mask,
            analysis.n_loss == sum(expected_mask),
        ]
        wrong = chat.Renderer(directory, None, {**entry, "gen_head_extra": ""}, marked_text=MARKED)
        results[name + "_disabled"] = wrong.analyze(record).problem
    return results
