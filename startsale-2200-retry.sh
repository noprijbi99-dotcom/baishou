#!/bin/bash
# BAISHOU v3 startSale() — execute retry (first attempt used a flag this command does not take; preview still valid)
export PATH="$HOME/.foundry/bin:$PATH"
RPC=https://bsc-dataseed.binance.org
C=0xE69708358EC640C0bc86980893a4Afd01Aff6F9B
OUT=~/workspace/baishou
RID=e7d7ce1381a0439dab4b8c3783c50a10

echo "Retrying the execute with the correct flags — preview e7d7ce13 is still valid, nothing was sent yet."
sleep 1
EXEC=$(baw contract-call execute --requestId "$RID" --json 2>&1)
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
