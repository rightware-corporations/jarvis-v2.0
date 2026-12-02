// INT01 acceptance for the fixed, dimensionless multiplication fixture only.
// The displayed answer is not a receipt: require a separate tool-specific check.
export function multiplicationFixtureCheck(text, toolCalls) {
  const result = /(?<![\p{L}\p{N}])84(?:[.,]0+)?(?![\p{L}\p{N}]|[.,]\d)/u.test(text);
  const unexpectedPercentage = /%|％|\bpor\s+cento\b|\bpercent(?:age)?\b/iu.test(text);
  return { result, unexpectedPercentage, toolActivity: Number.isInteger(toolCalls) && toolCalls > 0,
    pass: result && !unexpectedPercentage && Number.isInteger(toolCalls) && toolCalls > 0 };
}
