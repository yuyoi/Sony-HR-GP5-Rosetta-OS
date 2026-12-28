; BOOT GUARD: Sony starts with the last program used (number in battery RAM 0x462A1; 100-199 = user programs in RAM) and
; builds the DSP program from its effect numbers without checking them. A user program saved by the other model has
; numbers this firmware does not know: it loads garbage into the DSPs and hangs or crashes before the first screen (an
; HR-GP5 build put into an HR-MP5, and the other way round). Start on program 0 (INIT) when the RAM was last used by
; another firmware, or when the last power-on never got to ROSETTA. The user programs themselves are not touched.
        .equ BG_ID, 0x79F8               ; word: FW_ID of the build that last started here
        .equ BG_ON, 0x79FA               ; 0xA5 from power-on until ROSETTA is up (ros_entry clears it)
        .equ SONY_PROG, 0x62A1           ; Sony's last program number
bg_boot: LDC.B  #4,DP
        CMP.W   #FW_ID,@BG_ID
        BNE     bg1
        CMP.B   #0xA5,@BG_ON
        BNE     bg2
bg1:    CLR.B   @SONY_PROG
        MOV.W   #FW_ID,R0
        MOV.W   R0,@BG_ID
bg2:    MOV.B   #0xA5,@BG_ON
        PJMP    @MAIN_INIT
