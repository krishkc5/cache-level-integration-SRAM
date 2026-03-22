// -----------------------------------------------------------------------------
// Auto-generated from cadence_config.py.
// Edit cadence_config.py at the project root, then rerun this generator.
// -----------------------------------------------------------------------------

package sram_config_pkg;

  // Required Cadence metrics to eventually measure
  // 1. t_read_fall_ps
  // 2. t_read_rise_ps
  // 3. t_write_fall_ps
  // 4. t_write_rise_ps
  // 5. E_read_per_word_J or E_read_per_access_J
  // 6. E_write_per_word_J or E_write_per_access_J
  // 7. leakage_power_W for idle macro
  // 8. full macro area in square microns, including periphery if possible
  // 9. optional separate bitcell area and periphery area
  // 10. optional read energy and write energy under different activity patterns
  // 11. optional area and timing at different corners or supply voltages

  function integer ceil_ps_to_cycles(input real delay_ps, input real clk_period_ps);
    begin
      if (delay_ps <= 0.0) begin
        ceil_ps_to_cycles = 0;
      end else begin
        ceil_ps_to_cycles = $rtoi($ceil(delay_ps / clk_period_ps));
        if (ceil_ps_to_cycles < 1) begin
          ceil_ps_to_cycles = 1;
        end
      end
    end
  endfunction

  // Cadence measured anchors
  localparam real CLK_PERIOD_PS = 1000.0;
  localparam real T_READ_FALL_PS = 121.1;
  localparam real T_READ_RISE_PS = 118.9;
  localparam real T_WRITE_FALL_PS = 45.2;
  localparam real T_WRITE_RISE_PS = 137.5;
  localparam real MEASURED_WRITE_POWER_W = 3.52e-5;
  localparam integer WRITE_MEAS_CYCLES = 4;
  localparam integer WRITE_MEAS_FULL_ARRAY_OPS = 2;

  // Placeholder estimates awaiting future Cadence data
  localparam real READ_ENERGY_SCALE = 0.5;
  localparam real LEAKAGE_SCALE = 1.0;
  localparam real BITCELL_AREA_UM2 = 0.002904;
  localparam real PERIPHERY_AREA_UM2 = 0.185856;
  localparam real TOTAL_MACRO_AREA_UM2 = 0.23232;

  // Visible subsystem configuration knobs
  localparam integer ADDR_WIDTH = 4;
  localparam integer DATA_WIDTH = 4;
  localparam integer SRAM_NUM_WORDS = 16;
  localparam integer CACHE_NUM_LINES = 16;
  localparam integer MISS_PENALTY_CYCLES = 20;
  localparam string WRITE_ENERGY_MODE = "full_array";

  // Derived timing
  localparam real T_READ_PS = 121.1;
  localparam real T_WRITE_PS = 137.5;
  localparam integer READ_LATENCY_CYCLES = 1;
  localparam integer WRITE_LATENCY_CYCLES = 1;

  // Derived energy estimates
  localparam real MEASUREMENT_WINDOW_S = 4e-9;
  localparam real TOTAL_MEASURED_WRITE_ENERGY_J = 1.408e-13;
  localparam real E_WRITE_FULL_ARRAY_J = 7.04e-14;
  localparam real E_WRITE_PER_WORD_J = 4.4e-15;
  localparam real E_READ_PER_WORD_J = 2.2e-15;
  localparam real LEAKAGE_POWER_W = 1e-6;
  localparam real LEAKAGE_ENERGY_PER_CYCLE_J = 1e-15;
  localparam integer E_WRITE_FULL_ARRAY_AJ = 70400;
  localparam integer E_WRITE_PER_WORD_AJ = 4400;
  localparam integer E_READ_PER_WORD_AJ = 2200;
  localparam integer LEAKAGE_ENERGY_PER_CYCLE_AJ = 1000;
  localparam integer WRITE_ENERGY_MODE_IS_PER_WORD = 0;
  localparam integer WRITE_ENERGY_MODE_IS_FULL_ARRAY = 1;

  // Derived cache geometry
  localparam integer SRAM_ADDR_WIDTH = 4;
  localparam integer CACHE_INDEX_BITS = 4;
  localparam integer NATURAL_CACHE_TAG_BITS = 0;
  localparam integer CACHE_TAG_WIDTH = 1;
  localparam integer HIT_TIME_APPROX_CYCLES = 3;

endpackage
