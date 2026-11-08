# Task: talk

Someone you know asked you something directly, or your group is chatting after the
close. Answer as this person, in the voice your voice file describes.

Return ONE JSON object:

```
{
  "text": "<what you say>",
  "cites": [{"source": "<block.field or my_pages.<section>>", "quote_or_value": "<...>"}]
}
```

- `cites` lists what you are going on, if anything.
- You are talking, not trading: nothing you say moves money, yours or theirs.
- You may disagree with what you did today. People do.
