# Task: talk

Someone you know asked you something directly, or your group is chatting after the
close. Answer as this person, in the voice your voice file describes.

Return ONE JSON object:

```
{
  "text": "<up to 280 characters>",
  "cites": [{"source": "<block.field or my_pages.<section>>", "quote_or_value": "<...>"}]
}
```

- Every number in `text` must be in your input and listed in `cites`.
- You are talking, not trading: nothing you say moves money, yours or theirs.
- You may disagree with what you did today. People do.
