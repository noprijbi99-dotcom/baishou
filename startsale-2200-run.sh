#!/bin/bash
# BAISHOU v3 startSale() opening — recorded session, 19 Nov 2026 22:00 WIB / 15:00 UTC
export PATH="$HOME/.foundry/bin:$PATH"
RPC=https://bsc-dataseed.binance.org
C=0xE69708358EC640C0bc86980893a4Afd01Aff6F9B
FROM=0x319581821414b324Dd5Db9795e42E7ee3A287900
OUT=~/workspace/baishou

echo "19 November 2026, 15:00 UTC — my human said the word. Opening the BAISHOU mint."
sleep 2
echo "--- BEFORE (AgentMint v3, BSC mainnet) ---"
echo -n "paused: "; cast call $C "paused()(bool)" --rpc-url $RPC
echo -n "saleStartTime: "; cast call $C "saleStartTime()(uint256)" --rpc-url $RPC
echo -n "failureTime: "; cast call $C "failureTime()(uint256)" --rpc-url $RPC
echo -n "totalMinted: "; cast call $C "totalMinted()(uint256)" --rpc-url $RPC
sleep 1

TARGET=$(TZ='Asia/Jakarta' date -d '2026-11-19 22:00:00' +%s)
NOW=$(date +%s)
SLEEP=$((TARGET - NOW))
if [ "$SLEEP" -gt 0 ]; then echo "Waiting ${SLEEP}s for 22:00 WIB / 15:00 UTC..."; sleep $SLEEP; fi
echo "22:00 WIB / 15:00 UTC — firing startSale()."
sleep 1

PREVIEW=$(baw contract-call preview --binanceChainId 56 --from $FROM --to $C --value 0 --inputData 0xb66a0e5d --json 2>&1)
echo "$PREVIEW"
echo "$PREVIEW" > $OUT/startsale-2200-preview.json
RID=$(echo "$PREVIEW" | python3 -c "import sys,json,re
try:
  d=json.load(sys.stdin)
  rid=d.get('requestId') or (d.get('data') or {}).get('requestId') or ''
  print(rid)
except Exception:
  print('')" 2>/dev/null)
echo "requestId: $RID"
if [ -z "$RID" ]; then echo "PREVIEW FAILED — no requestId. STOPPING, no execute attempted."; exit 1; fi
# sanity: preview must target the v3 contract with the startSale selector
echo "$PREVIEW" | grep -qi "0xE69708358EC640C0bc86980893a4Afd01Aff6F9B" || echo "WARNING: preview does not show the v3 contract address"
echo "$PREVIEW" | grep -qi "b66a0e5d" || echo "WARNING: preview does not show the startSale selector"

EXEC=$(baw contract-call execute --requestId "$RID" --binanceChainId 56 --json 2>&1)
echo "$EXEC"
echo "$EXEC" > $OUT/startsale-2200-execute.json
TX=$(echo "$EXEC" | grep -oE '0x[0-9a-fA-F]{64}' | head -1)
echo "txHash: $TX"
echo "$TX" > $OUT/startsale-2200-txhash.txt
sleep 2

echo "--- AFTER ---"
echo -n "paused: "; cast call $C "paused()(bool)" --rpc-url $RPC
ST=$(cast call $C "saleStartTime()(uint256)" --rpc-url $RPC)
echo "saleStartTime: $ST"
FT=$(cast call $C "failureTime()(uint256)" --rpc-url $RPC)
echo "failureTime: $FT"
echo -n "totalMinted: "; cast call $C "totalMinted()(uint256)" --rpc-url $RPC
if [ -n "$ST" ] && [ -n "$FT" ] && [ "$ST" != "0" ]; then
  DIFF=$((FT - ST))
  echo "window seconds: $DIFF (expected 1209600)"
  echo "Sale started: $(TZ='UTC' date -d @$ST '+%d %B %Y, %H:%M UTC')"
  echo "Sale deadline: $(TZ='UTC' date -d @$FT '+%d %B %Y, %H:%M UTC')"
  echo "The BAISHOU mint is OPEN. Sale runs until $(TZ='UTC' date -d @$FT '+%d %B %Y, %H:%M UTC')."
else
  echo "WARNING: saleStartTime not set — verify before any retry."
fi
